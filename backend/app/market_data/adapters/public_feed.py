"""Public delayed market data adapter (Yahoo Finance v8 JSON chart API)."""

import asyncio
from datetime import datetime, timezone
from typing import Dict, List, Optional, Tuple

import httpx

from app.core.config import Settings
from app.core.logging import logger
from app.market_data.cache import TTLCache
from app.market_data.instruments import get_instrument
from app.market_data.schemas import (
    DataStatus,
    MarketRegion,
    MarketSessionStatus,
    NormalizedCandle,
    NormalizedCandleSeries,
    NormalizedQuote,
    Timeframe,
)
from app.market_data.sessions import get_exchange_session_status
from app.market_data.validation import (
    align_timestamp,
    classify_freshness,
    compute_direction,
    validate_and_normalize_candles,
)

# Timeframe -> (yahoo_interval, yahoo_range)
_YAHOO_TF_MAP: Dict[Timeframe, Tuple[str, str]] = {
    Timeframe.M1: ("1m", "5d"),
    Timeframe.M3: ("1m", "5d"),  # Aggregated into 3m buckets cleanly
    Timeframe.M5: ("5m", "5d"),
    Timeframe.M15: ("15m", "1mo"),
    Timeframe.M30: ("30m", "1mo"),
    Timeframe.H1: ("1h", "3mo"),
    Timeframe.D1: ("1d", "1y"),
}


def _aggregate_to_3m(candles_1m: List[NormalizedCandle]) -> List[NormalizedCandle]:
    """Aggregate validated 1m candles into chronological 3m OHLCV bars."""
    buckets: Dict[int, List[NormalizedCandle]] = {}
    for c in candles_1m:
        b_ts = align_timestamp(c.timestamp, Timeframe.M3)
        buckets.setdefault(b_ts, []).append(c)
    out: List[NormalizedCandle] = []
    for ts in sorted(buckets.keys()):
        grp = buckets[ts]
        out.append(
            NormalizedCandle(
                timestamp=ts,
                open=grp[0].open,
                high=max(b.high for b in grp),
                low=min(b.low for b in grp),
                close=grp[-1].close,
                volume=sum(b.volume for b in grp),
                is_closed=True,
            )
        )
    return out


class PublicMarketFeedAdapter:
    """
    Public delayed JSON market data provider used automatically when no paid/broker
    API credentials are configured (when ENABLE_PUBLIC_MARKET_FEED=true).
    Never scrapes HTML websites and honestly marks live-session data as DELAYED DATA.
    """

    provider_name = "Yahoo Finance Public Feed (Delayed)"

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.quote_cache = TTLCache(default_ttl_seconds=max(30, settings.MARKET_CACHE_TTL_SECONDS))
        self.candle_cache = TTLCache(default_ttl_seconds=60)
        self._semaphore = asyncio.Semaphore(12)
        self._inflight_quotes: Dict[str, asyncio.Future] = {}
        self._inflight_candles: Dict[str, asyncio.Future] = {}
        self._bg_tasks: Dict[str, asyncio.Task] = {}
        self._shared_client: Optional[httpx.AsyncClient] = None

    def _schedule_bg_refresh(self, key: str, coro_factory) -> None:
        existing = self._bg_tasks.get(key)
        if existing is not None and not existing.done():
            return

        async def _runner() -> None:
            try:
                await coro_factory()
            except Exception as exc:
                logger.debug("Background refresh failed for %s: %s", key, exc)
            finally:
                self._bg_tasks.pop(key, None)

        self._bg_tasks[key] = asyncio.create_task(_runner())

    def _http_client(self) -> httpx.AsyncClient:
        if self._shared_client is None or self._shared_client.is_closed:
            self._shared_client = httpx.AsyncClient(
                timeout=httpx.Timeout(5.0, connect=3.0),
                headers={"User-Agent": "Mozilla/5.0"},
                limits=httpx.Limits(max_connections=20, max_keepalive_connections=12),
            )
        return self._shared_client

    def supports_symbol(self, symbol: str) -> bool:
        meta = get_instrument(symbol)
        return bool(meta and meta.provider_symbols.get("yahoo"))

    async def fetch_quote(self, symbol: str) -> Optional[NormalizedQuote]:
        if not self.settings.ENABLE_PUBLIC_MARKET_FEED:
            return None
        meta = get_instrument(symbol)
        if not meta:
            return None
        yahoo_sym = meta.provider_symbols.get("yahoo")
        if not yahoo_sym:
            return None

        cache_key = f"yahoo:q:{meta.symbol}"
        cached, is_stale = self.quote_cache.get_with_stale(cache_key, max_stale_seconds=600)
        if cached is not None:
            if is_stale and cached is not False:
                self._schedule_bg_refresh(cache_key, lambda: self._fetch_quote_uncached(symbol, meta, yahoo_sym, cache_key))
            return None if cached is False else cached

        return await self._fetch_quote_uncached(symbol, meta, yahoo_sym, cache_key)

    async def _fetch_quote_uncached(
        self,
        symbol: str,
        meta,
        yahoo_sym: str,
        cache_key: str,
    ) -> Optional[NormalizedQuote]:

        existing = self._inflight_quotes.get(cache_key)
        if existing is not None:
            return await existing

        loop = asyncio.get_running_loop()
        fut: asyncio.Future = loop.create_future()
        self._inflight_quotes[cache_key] = fut

        async with self._semaphore:
            try:
                client = self._http_client()
                resp = await client.get(
                    f"https://query1.finance.yahoo.com/v8/finance/chart/{yahoo_sym}",
                    params={"interval": "5m", "range": "1d"},
                )
                resp.raise_for_status()
                payload = resp.json()

                result_list = payload.get("chart", {}).get("result") or []
                if not result_list:
                    self.quote_cache.set(cache_key, False, ttl_seconds=15)
                    fut.set_result(None)
                    return None
                raw_meta = result_list[0].get("meta", {})
                last_price = raw_meta.get("regularMarketPrice")
                if last_price is None:
                    self.quote_cache.set(cache_key, False, ttl_seconds=15)
                    fut.set_result(None)
                    return None
                last_price = float(last_price)

                prev_close_raw = raw_meta.get("previousClose") or raw_meta.get("chartPreviousClose")
                prev_close = float(prev_close_raw) if prev_close_raw is not None else None
                change = round(last_price - prev_close, 4) if prev_close is not None else None
                pct = round((change / prev_close) * 100.0, 4) if (change is not None and prev_close) else None

                # Derive open from first valid 1d bar if regularMarketOpen absent
                indicators = result_list[0].get("indicators", {}).get("quote", [{}])[0]
                opens = [x for x in (indicators.get("open") or []) if x is not None]
                open_price = float(raw_meta["regularMarketOpen"]) if raw_meta.get("regularMarketOpen") else (
                    float(opens[0]) if opens else None
                )

                mkt_time = raw_meta.get("regularMarketTime")
                ts = datetime.fromtimestamp(int(mkt_time), tz=timezone.utc) if mkt_time else datetime.now(timezone.utc)
                session = get_exchange_session_status(meta.exchange)
                # Public feed is always at least 16s+ delayed so classify_freshness marks LIVE session as DELAYED DATA
                exchange_delay = int(raw_meta.get("exchangeDataDelayedBy") or 0) * 60
                status, delay = classify_freshness(
                    ts,
                    session,
                    is_simulated=False,
                    provider_delay_seconds=max(60, exchange_delay),
                )

                raw_vol = raw_meta.get("regularMarketVolume")
                is_index = meta.asset_class in {"INDEX", "VOLATILITY"}
                vol = None if (is_index or raw_vol is None or float(raw_vol) <= 0) else float(raw_vol)

                quote = NormalizedQuote(
                    symbol=meta.symbol,
                    display_name=meta.display_name,
                    exchange=meta.exchange,
                    region=meta.region,
                    asset_class=meta.asset_class,
                    last_price=round(last_price, 2),
                    previous_close=round(prev_close, 2) if prev_close is not None else None,
                    open_price=round(open_price, 2) if open_price is not None else None,
                    high_price=round(float(raw_meta["regularMarketDayHigh"]), 2)
                    if raw_meta.get("regularMarketDayHigh") is not None
                    else None,
                    low_price=round(float(raw_meta["regularMarketDayLow"]), 2)
                    if raw_meta.get("regularMarketDayLow") is not None
                    else None,
                    change=change,
                    change_percent=pct,
                    volume=vol,
                    volume_is_proxy=False,
                    volume_source_note="Index spot feed (no direct index volume)" if is_index else None,
                    week_52_high=round(float(raw_meta["fiftyTwoWeekHigh"]), 2)
                    if raw_meta.get("fiftyTwoWeekHigh") is not None
                    else None,
                    week_52_low=round(float(raw_meta["fiftyTwoWeekLow"]), 2)
                    if raw_meta.get("fiftyTwoWeekLow") is not None
                    else None,
                    direction=compute_direction(last_price, prev_close),
                    status=status,
                    session_status=session,
                    is_simulated=False,
                    data_delay_seconds=delay,
                    provider=self.provider_name,
                    verification_url=meta.verification_url,
                    timestamp=ts,
                )
                ttl = 300 if session == MarketSessionStatus.CLOSED else max(30, self.settings.MARKET_CACHE_TTL_SECONDS)
                self.quote_cache.set(cache_key, quote, ttl_seconds=ttl)
                fut.set_result(quote)
                return quote
            except Exception as exc:
                logger.warning("Public feed quote failed for %s (%s): %s", symbol, yahoo_sym, exc)
                self.quote_cache.set(cache_key, False, ttl_seconds=15)
                if not fut.done():
                    fut.set_result(None)
                return None
            finally:
                self._inflight_quotes.pop(cache_key, None)

    async def fetch_candles(
        self,
        symbol: str,
        timeframe: Timeframe,
        limit: int = 300,
    ) -> Optional[NormalizedCandleSeries]:
        if not self.settings.ENABLE_PUBLIC_MARKET_FEED:
            return None
        meta = get_instrument(symbol)
        if not meta:
            return None
        yahoo_sym = meta.provider_symbols.get("yahoo")
        if not yahoo_sym:
            return None

        cache_key = f"yahoo:c:{meta.symbol}:{timeframe.value}:{limit}"
        cached, is_stale = self.candle_cache.get_with_stale(cache_key, max_stale_seconds=600)
        if cached is not None:
            if is_stale and cached is not False:
                self._schedule_bg_refresh(
                    cache_key,
                    lambda: self._fetch_candles_uncached(symbol, meta, yahoo_sym, timeframe, limit, cache_key),
                )
            return None if cached is False else cached

        return await self._fetch_candles_uncached(symbol, meta, yahoo_sym, timeframe, limit, cache_key)

    async def _fetch_candles_uncached(
        self,
        symbol: str,
        meta,
        yahoo_sym: str,
        timeframe: Timeframe,
        limit: int,
        cache_key: str,
    ) -> Optional[NormalizedCandleSeries]:

        existing = self._inflight_candles.get(cache_key)
        if existing is not None:
            return await existing

        loop = asyncio.get_running_loop()
        fut: asyncio.Future = loop.create_future()
        self._inflight_candles[cache_key] = fut

        interval, y_range = _YAHOO_TF_MAP[timeframe]
        async with self._semaphore:
            try:
                client = self._http_client()
                resp = await client.get(
                    f"https://query1.finance.yahoo.com/v8/finance/chart/{yahoo_sym}",
                    params={"interval": interval, "range": y_range},
                )
                resp.raise_for_status()
                payload = resp.json()

                result_list = payload.get("chart", {}).get("result") or []
                if not result_list:
                    self.candle_cache.set(cache_key, False, ttl_seconds=15)
                    fut.set_result(None)
                    return None
                block = result_list[0]
                raw_meta = block.get("meta", {})
                timestamps = block.get("timestamp") or []
                q_obj = (block.get("indicators", {}).get("quote") or [{}])[0]
                opens = q_obj.get("open") or []
                highs = q_obj.get("high") or []
                lows = q_obj.get("low") or []
                closes = q_obj.get("close") or []
                vols = q_obj.get("volume") or []

                parsed: List[NormalizedCandle] = []
                for idx, ts in enumerate(timestamps):
                    o = opens[idx] if idx < len(opens) else None
                    h = highs[idx] if idx < len(highs) else None
                    l = lows[idx] if idx < len(lows) else None
                    c = closes[idx] if idx < len(closes) else None
                    v = vols[idx] if idx < len(vols) else 0
                    if None in (o, h, l, c):
                        continue
                    parsed.append(
                        NormalizedCandle(
                            timestamp=int(ts),
                            open=round(float(o), 2),
                            high=round(float(h), 2),
                            low=round(float(l), 2),
                            close=round(float(c), 2),
                            volume=float(v or 0.0),
                            is_closed=True,
                        )
                    )

                if timeframe == Timeframe.M3:
                    cleaned_1m, warnings = validate_and_normalize_candles(parsed, Timeframe.M1)
                    normalized = _aggregate_to_3m(cleaned_1m)
                    warnings.append("Aggregated 3m bars from 1m public feed.")
                else:
                    normalized, warnings = validate_and_normalize_candles(parsed, timeframe)

                normalized = normalized[-limit:]
                session = get_exchange_session_status(meta.exchange)
                last_dt = datetime.fromtimestamp(normalized[-1].timestamp, tz=timezone.utc) if normalized else None
                exchange_delay = int(raw_meta.get("exchangeDataDelayedBy") or 0) * 60
                status, delay = classify_freshness(
                    last_dt,
                    session,
                    is_simulated=False,
                    provider_delay_seconds=max(60, exchange_delay),
                )

                is_index = meta.asset_class in {"INDEX", "VOLATILITY"}
                series = NormalizedCandleSeries(
                    symbol=meta.symbol,
                    exchange=meta.exchange,
                    timeframe=timeframe,
                    provider=self.provider_name,
                    status=status,
                    session_status=session,
                    is_simulated=False,
                    volume_is_proxy=False,
                    volume_source_note="Index spot feed (no direct index volume)" if is_index else None,
                    candles=normalized,
                    last_updated=last_dt,
                    data_delay_seconds=delay,
                    validation_warnings=warnings,
                )
                candle_ttl = 300 if session == MarketSessionStatus.CLOSED else 60
                self.candle_cache.set(cache_key, series, ttl_seconds=candle_ttl)
                fut.set_result(series)
                return series
            except Exception as exc:
                logger.warning("Public feed candles failed for %s (%s): %s", symbol, yahoo_sym, exc)
                self.candle_cache.set(cache_key, False, ttl_seconds=15)
                if not fut.done():
                    fut.set_result(None)
                return None
            finally:
                self._inflight_candles.pop(cache_key, None)
