"""Authorized Indian Broker API adapter (Kite Connect, DhanHQ v2, Upstox v2)."""

from datetime import datetime, timedelta, timezone
from typing import Dict, List, Optional

from app.core.config import Settings
from app.core.logging import logger
from app.market_data.adapters.base import BaseMarketDataAdapter
from app.market_data.instruments import get_instrument
from app.market_data.schemas import (
    AdapterCategory,
    DataStatus,
    MarketRegion,
    NormalizedCandle,
    NormalizedCandleSeries,
    NormalizedQuote,
    Timeframe,
)
from app.market_data.sessions import get_exchange_session_status
from app.market_data.validation import (
    classify_freshness,
    compute_direction,
    validate_and_normalize_candles,
)

KITE_INTERVAL_MAP: Dict[Timeframe, str] = {
    Timeframe.M1: "minute",
    Timeframe.M3: "3minute",
    Timeframe.M5: "5minute",
    Timeframe.M15: "15minute",
    Timeframe.M30: "30minute",
    Timeframe.H1: "60minute",
    Timeframe.D1: "day",
}

UPSTOX_INTERVAL_MAP: Dict[Timeframe, str] = {
    Timeframe.M1: "1minute",
    Timeframe.M3: "1minute",  # Aggregated if needed
    Timeframe.M5: "5minute",
    Timeframe.M15: "15minute",
    Timeframe.M30: "30minute",
    Timeframe.H1: "60minute",
    Timeframe.D1: "day",
}


class BrokerApiAdapter(BaseMarketDataAdapter):
    """Adapter for authorized Indian broker APIs (Kite Connect, DhanHQ, Upstox)."""

    adapter_id = "broker_api"
    category = AdapterCategory.BROKER

    def __init__(self, settings: Settings) -> None:
        self.provider_name = self._detect_provider_name(settings)
        super().__init__(settings=settings, rate_capacity=10, refill_per_second=3.0)

    @staticmethod
    def _detect_provider_name(settings: Settings) -> str:
        if settings.KITE_API_KEY and settings.KITE_ACCESS_TOKEN:
            return "Zerodha Kite Connect"
        if settings.DHAN_CLIENT_ID and settings.DHAN_ACCESS_TOKEN:
            return "DhanHQ v2"
        if settings.UPSTOX_ACCESS_TOKEN:
            return "Upstox v2"
        return "Broker API (Unconfigured)"

    def default_exchange(self) -> str:
        return "NSE"

    def is_configured(self) -> bool:
        return bool(
            (self.settings.KITE_API_KEY and self.settings.KITE_ACCESS_TOKEN)
            or (self.settings.DHAN_CLIENT_ID and self.settings.DHAN_ACCESS_TOKEN)
            or self.settings.UPSTOX_ACCESS_TOKEN
        )

    def missing_requirements(self) -> List[str]:
        if self.is_configured():
            return []
        return [
            "Configure one authorized broker feed in backend .env: "
            "(KITE_API_KEY + KITE_ACCESS_TOKEN) or "
            "(DHAN_CLIENT_ID + DHAN_ACCESS_TOKEN) or "
            "(UPSTOX_ACCESS_TOKEN)"
        ]

    async def fetch_quote(self, symbol: str) -> NormalizedQuote:
        if not self.is_configured():
            return self.unavailable_quote(
                symbol,
                "Broker API credentials are not configured. Set Kite, Dhan, or Upstox credentials on the backend.",
            )

        cache_key = f"quote:{symbol.upper()}"
        cached = self.cache.get(cache_key)
        if cached is not None:
            return cached

        await self.rate_limiter.acquire()
        meta = get_instrument(symbol)
        if not meta:
            return self.unavailable_quote(symbol, f"Unsupported instrument '{symbol}'.")

        try:
            if self.settings.KITE_API_KEY and self.settings.KITE_ACCESS_TOKEN:
                quote = await self._fetch_kite_quote(symbol, meta.provider_symbols.get("kite", f"{meta.exchange}:{symbol}"))
            elif self.settings.UPSTOX_ACCESS_TOKEN:
                quote = await self._fetch_upstox_quote(symbol, meta.provider_symbols.get("upstox", ""))
            else:
                return self.unavailable_quote(symbol, "DhanHQ quote mapping not yet configured for this symbol.")

            self.cache.set(cache_key, quote)
            self.mark_success(quote.status, quote.data_delay_seconds)
            return quote
        except Exception as exc:
            logger.warning("Broker quote fetch failed for %s: %s", symbol, exc)
            self.mark_error(str(exc))
            return self.unavailable_quote(symbol, f"Broker API request failed: {exc}")

    async def _fetch_kite_quote(self, canonical_symbol: str, kite_symbol: str) -> NormalizedQuote:
        meta = get_instrument(canonical_symbol)
        headers = {
            "X-Kite-Version": "3",
            "Authorization": f"token {self.settings.KITE_API_KEY}:{self.settings.KITE_ACCESS_TOKEN}",
        }
        async with self._http_client(headers=headers) as client:
            resp = await client.get("https://api.kite.trade/quote", params={"i": kite_symbol})
            resp.raise_for_status()
            payload = resp.json()

        raw = payload.get("data", {}).get(kite_symbol)
        if not raw:
            return self.unavailable_quote(canonical_symbol, f"Kite returned empty quote for {kite_symbol}")

        ohlc = raw.get("ohlc", {})
        last_price = float(raw.get("last_price")) if raw.get("last_price") is not None else None
        prev_close = float(ohlc.get("close")) if ohlc.get("close") is not None else None
        change = (last_price - prev_close) if (last_price is not None and prev_close is not None) else None
        change_pct = ((change / prev_close) * 100.0) if (change is not None and prev_close) else None

        ts_str = raw.get("timestamp")
        ts = datetime.fromisoformat(ts_str).astimezone(timezone.utc) if ts_str else datetime.now(timezone.utc)
        exchange = meta.exchange if meta else "NSE"
        session = get_exchange_session_status(exchange)
        status, delay = classify_freshness(ts, session, is_simulated=False, provider_delay_seconds=0)

        is_index = meta.asset_class == "INDEX" if meta else False
        vol = raw.get("volume")
        return NormalizedQuote(
            symbol=meta.symbol if meta else canonical_symbol.upper(),
            display_name=meta.display_name if meta else canonical_symbol.upper(),
            exchange=exchange,
            region=meta.region if meta else MarketRegion.INDIA_NSE,
            asset_class=meta.asset_class if meta else "EQUITY",
            last_price=last_price,
            previous_close=prev_close,
            open_price=ohlc.get("open"),
            high_price=ohlc.get("high"),
            low_price=ohlc.get("low"),
            change=round(change, 4) if change is not None else None,
            change_percent=round(change_pct, 4) if change_pct is not None else None,
            volume=float(vol) if vol is not None else None,
            volume_is_proxy=False,
            volume_source_note="Index spot feed (no direct index volume)" if is_index and not vol else None,
            direction=compute_direction(last_price, prev_close),
            status=status,
            session_status=session,
            is_simulated=False,
            data_delay_seconds=delay,
            provider=self.provider_name,
            verification_url=meta.verification_url if meta else None,
            timestamp=ts,
        )

    async def _fetch_upstox_quote(self, canonical_symbol: str, instrument_key: str) -> NormalizedQuote:
        meta = get_instrument(canonical_symbol)
        if not instrument_key:
            return self.unavailable_quote(canonical_symbol, f"No Upstox instrument key mapped for {canonical_symbol}.")

        headers = {
            "Accept": "application/json",
            "Authorization": f"Bearer {self.settings.UPSTOX_ACCESS_TOKEN}",
        }
        async with self._http_client(headers=headers) as client:
            resp = await client.get(
                "https://api.upstox.com/v2/market-quote/quotes",
                params={"instrument_key": instrument_key},
            )
            resp.raise_for_status()
            payload = resp.json()

        data_map = payload.get("data", {})
        raw = next(iter(data_map.values()), None)
        if not raw:
            return self.unavailable_quote(canonical_symbol, f"Upstox returned empty quote for {instrument_key}")

        ohlc = raw.get("ohlc", {})
        last_price = float(raw.get("last_price")) if raw.get("last_price") is not None else None
        prev_close = float(ohlc.get("close")) if ohlc.get("close") is not None else None
        change = (last_price - prev_close) if (last_price is not None and prev_close is not None) else None
        change_pct = ((change / prev_close) * 100.0) if (change is not None and prev_close) else None
        ts = datetime.now(timezone.utc)
        exchange = meta.exchange if meta else "NSE"
        session = get_exchange_session_status(exchange)
        status, delay = classify_freshness(ts, session, is_simulated=False, provider_delay_seconds=0)

        return NormalizedQuote(
            symbol=meta.symbol if meta else canonical_symbol.upper(),
            display_name=meta.display_name if meta else canonical_symbol.upper(),
            exchange=exchange,
            region=meta.region if meta else MarketRegion.INDIA_NSE,
            asset_class=meta.asset_class if meta else "EQUITY",
            last_price=last_price,
            previous_close=prev_close,
            open_price=ohlc.get("open"),
            high_price=ohlc.get("high"),
            low_price=ohlc.get("low"),
            change=round(change, 4) if change is not None else None,
            change_percent=round(change_pct, 4) if change_pct is not None else None,
            volume=float(raw["volume"]) if raw.get("volume") is not None else None,
            direction=compute_direction(last_price, prev_close),
            status=status,
            session_status=session,
            is_simulated=False,
            data_delay_seconds=delay,
            provider=self.provider_name,
            verification_url=meta.verification_url if meta else None,
            timestamp=ts,
        )

    async def fetch_candles(
        self,
        symbol: str,
        timeframe: Timeframe,
        limit: int = 200,
    ) -> NormalizedCandleSeries:
        if not self.is_configured():
            return self.unavailable_candles(
                symbol,
                timeframe,
                "Broker API credentials are not configured for historical/intraday candles.",
            )

        meta = get_instrument(symbol)
        if not meta:
            return self.unavailable_candles(symbol, timeframe, f"Unsupported instrument '{symbol}'.")

        await self.rate_limiter.acquire()
        if self.settings.UPSTOX_ACCESS_TOKEN and meta.provider_symbols.get("upstox"):
            try:
                instrument_key = meta.provider_symbols["upstox"]
                interval = UPSTOX_INTERVAL_MAP[timeframe]
                to_date = datetime.now(timezone.utc).date().isoformat()
                from_date = (datetime.now(timezone.utc).date() - timedelta(days=30 if timeframe != Timeframe.D1 else 365)).isoformat()
                headers = {
                    "Accept": "application/json",
                    "Authorization": f"Bearer {self.settings.UPSTOX_ACCESS_TOKEN}",
                }
                async with self._http_client(headers=headers) as client:
                    url = f"https://api.upstox.com/v2/historical-candle/{instrument_key}/{interval}/{to_date}/{from_date}"
                    resp = await client.get(url)
                    resp.raise_for_status()
                    raw_candles = resp.json().get("data", {}).get("candles", [])

                parsed: List[NormalizedCandle] = []
                for row in raw_candles[-limit:]:
                    # Upstox row format: [iso_timestamp, open, high, low, close, volume, oi]
                    dt = datetime.fromisoformat(row[0]).astimezone(timezone.utc)
                    parsed.append(
                        NormalizedCandle(
                            timestamp=int(dt.timestamp()),
                            open=float(row[1]),
                            high=float(row[2]),
                            low=float(row[3]),
                            close=float(row[4]),
                            volume=float(row[5] or 0.0),
                            is_closed=True,
                        )
                    )
                normalized, warnings = validate_and_normalize_candles(parsed, timeframe)
                session = get_exchange_session_status(meta.exchange)
                last_dt = datetime.fromtimestamp(normalized[-1].timestamp, tz=timezone.utc) if normalized else None
                status, delay = classify_freshness(last_dt, session, is_simulated=False, provider_delay_seconds=0)
                self.mark_success(status, delay)
                return NormalizedCandleSeries(
                    symbol=meta.symbol,
                    exchange=meta.exchange,
                    timeframe=timeframe,
                    provider=self.provider_name,
                    status=status,
                    session_status=session,
                    is_simulated=False,
                    candles=normalized,
                    last_updated=last_dt,
                    data_delay_seconds=delay,
                    validation_warnings=warnings,
                )
            except Exception as exc:
                self.mark_error(str(exc))
                return self.unavailable_candles(symbol, timeframe, f"Upstox candle request failed: {exc}")

        return self.unavailable_candles(
            symbol,
            timeframe,
            "Historical candle instrument-token mapping requires an authorized broker instrument token.",
        )
