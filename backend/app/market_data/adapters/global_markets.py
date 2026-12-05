"""Authorized Global Market Data Provider Adapter (US, Asian, European markets)."""

from datetime import datetime, timezone
from typing import Dict, List

from app.core.config import Settings
from app.core.logging import logger
from app.market_data.adapters.base import BaseMarketDataAdapter
from app.market_data.instruments import get_instrument
from app.market_data.schemas import (
    AdapterCategory,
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

TWELVEDATA_INTERVAL_MAP: Dict[Timeframe, str] = {
    Timeframe.M1: "1min",
    Timeframe.M3: "5min",  # 3m not native on TwelveData; warn or map cleanly
    Timeframe.M5: "5min",
    Timeframe.M15: "15min",
    Timeframe.M30: "30min",
    Timeframe.H1: "1h",
    Timeframe.D1: "1day",
}


class GlobalMarketsAdapter(BaseMarketDataAdapter):
    """Adapter for US, Asian, and European indices using authorized APIs (TwelveData / Finnhub)."""

    adapter_id = "global_markets"
    category = AdapterCategory.GLOBAL

    def __init__(self, settings: Settings) -> None:
        if settings.TWELVE_DATA_API_KEY:
            self.provider_name = "Twelve Data"
        elif settings.FINNHUB_API_KEY:
            self.provider_name = "Finnhub"
        elif settings.ALPHA_VANTAGE_API_KEY:
            self.provider_name = "Alpha Vantage"
        else:
            self.provider_name = "Global Markets API (Unconfigured)"
        super().__init__(settings=settings, rate_capacity=8, refill_per_second=0.2)

    def default_exchange(self) -> str:
        return "NYSE"

    def is_configured(self) -> bool:
        return bool(
            self.settings.TWELVE_DATA_API_KEY
            or self.settings.FINNHUB_API_KEY
            or self.settings.ALPHA_VANTAGE_API_KEY
        )

    def missing_requirements(self) -> List[str]:
        if self.is_configured():
            return []
        return [
            "Configure one authorized global market API key in backend .env: "
            "TWELVE_DATA_API_KEY, FINNHUB_API_KEY, or ALPHA_VANTAGE_API_KEY"
        ]

    async def fetch_quote(self, symbol: str) -> NormalizedQuote:
        if not self.is_configured():
            return self.unavailable_quote(
                symbol,
                "Global market API key not configured. Website scraping of investing.com is prohibited.",
            )

        cache_key = f"global:quote:{symbol.upper()}"
        cached = self.cache.get(cache_key)
        if cached is not None:
            return cached

        meta = get_instrument(symbol)
        if not meta:
            return self.unavailable_quote(symbol, f"Unknown global symbol '{symbol}'.")

        await self.rate_limiter.acquire()
        try:
            if self.settings.TWELVE_DATA_API_KEY:
                quote = await self._fetch_twelvedata_quote(symbol, meta.provider_symbols.get("twelvedata", symbol))
            elif self.settings.FINNHUB_API_KEY:
                quote = await self._fetch_finnhub_quote(symbol, meta.provider_symbols.get("finnhub", symbol))
            else:
                return self.unavailable_quote(symbol, "Alpha Vantage index ETF mapping requires explicit configuration.")

            self.cache.set(cache_key, quote)
            self.mark_success(quote.status, quote.data_delay_seconds)
            return quote
        except Exception as exc:
            logger.warning("Global quote fetch failed for %s: %s", symbol, exc)
            self.mark_error(str(exc))
            return self.unavailable_quote(symbol, f"Global market API error: {exc}")

    async def _fetch_twelvedata_quote(self, canonical_symbol: str, td_symbol: str) -> NormalizedQuote:
        meta = get_instrument(canonical_symbol)
        async with self._http_client() as client:
            resp = await client.get(
                "https://api.twelvedata.com/quote",
                params={"symbol": td_symbol, "apikey": self.settings.TWELVE_DATA_API_KEY},
            )
            resp.raise_for_status()
            raw = resp.json()

        if raw.get("status") == "error" or "close" not in raw:
            raise ValueError(raw.get("message", f"No quote data for {td_symbol}"))

        last_price = float(raw["close"])
        prev_close = float(raw["previous_close"]) if raw.get("previous_close") else None
        change = float(raw["change"]) if raw.get("change") else (
            (last_price - prev_close) if prev_close is not None else None
        )
        pct = float(raw["percent_change"]) if raw.get("percent_change") else (
            ((change / prev_close) * 100.0) if (change is not None and prev_close) else None
        )
        epoch = raw.get("timestamp")
        ts = datetime.fromtimestamp(int(epoch), tz=timezone.utc) if epoch else datetime.now(timezone.utc)
        exchange = meta.exchange if meta else "NYSE"
        session = get_exchange_session_status(exchange)
        status, delay = classify_freshness(ts, session, is_simulated=False, provider_delay_seconds=15)

        return NormalizedQuote(
            symbol=meta.symbol if meta else canonical_symbol.upper(),
            display_name=meta.display_name if meta else canonical_symbol.upper(),
            exchange=exchange,
            region=meta.region if meta else MarketRegion.US,
            asset_class=meta.asset_class if meta else "INDEX",
            last_price=last_price,
            previous_close=prev_close,
            open_price=float(raw["open"]) if raw.get("open") else None,
            high_price=float(raw["high"]) if raw.get("high") else None,
            low_price=float(raw["low"]) if raw.get("low") else None,
            change=round(change, 4) if change is not None else None,
            change_percent=round(pct, 4) if pct is not None else None,
            volume=float(raw["volume"]) if raw.get("volume") else None,
            direction=compute_direction(last_price, prev_close),
            status=status,
            session_status=session,
            is_simulated=False,
            data_delay_seconds=delay,
            provider=self.provider_name,
            verification_url=meta.verification_url if meta else None,
            timestamp=ts,
        )

    async def _fetch_finnhub_quote(self, canonical_symbol: str, fh_symbol: str) -> NormalizedQuote:
        meta = get_instrument(canonical_symbol)
        async with self._http_client() as client:
            resp = await client.get(
                "https://finnhub.io/api/v1/quote",
                params={"symbol": fh_symbol, "token": self.settings.FINNHUB_API_KEY},
            )
            resp.raise_for_status()
            raw = resp.json()

        last_price = float(raw["c"]) if raw.get("c") else None
        if last_price is None or last_price <= 0:
            raise ValueError(f"Finnhub returned empty quote for {fh_symbol}")

        prev_close = float(raw["pc"]) if raw.get("pc") else None
        change = float(raw["d"]) if raw.get("d") is not None else None
        pct = float(raw["dp"]) if raw.get("dp") is not None else None
        ts = datetime.fromtimestamp(int(raw["t"]), tz=timezone.utc) if raw.get("t") else datetime.now(timezone.utc)
        exchange = meta.exchange if meta else "NYSE"
        session = get_exchange_session_status(exchange)
        status, delay = classify_freshness(ts, session, is_simulated=False, provider_delay_seconds=15)

        return NormalizedQuote(
            symbol=meta.symbol if meta else canonical_symbol.upper(),
            display_name=meta.display_name if meta else canonical_symbol.upper(),
            exchange=exchange,
            region=meta.region if meta else MarketRegion.US,
            asset_class=meta.asset_class if meta else "INDEX",
            last_price=last_price,
            previous_close=prev_close,
            open_price=float(raw["o"]) if raw.get("o") else None,
            high_price=float(raw["h"]) if raw.get("h") else None,
            low_price=float(raw["l"]) if raw.get("l") else None,
            change=change,
            change_percent=pct,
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
        if not self.settings.TWELVE_DATA_API_KEY:
            return self.unavailable_candles(
                symbol,
                timeframe,
                "TWELVE_DATA_API_KEY is required for global historical candle series.",
            )

        meta = get_instrument(symbol)
        if not meta:
            return self.unavailable_candles(symbol, timeframe, f"Unknown global symbol '{symbol}'.")

        td_symbol = meta.provider_symbols.get("twelvedata")
        if not td_symbol:
            return self.unavailable_candles(symbol, timeframe, f"No TwelveData symbol mapped for {symbol}.")

        await self.rate_limiter.acquire()
        try:
            async with self._http_client() as client:
                resp = await client.get(
                    "https://api.twelvedata.com/time_series",
                    params={
                        "symbol": td_symbol,
                        "interval": TWELVEDATA_INTERVAL_MAP[timeframe],
                        "outputsize": min(limit, 500),
                        "apikey": self.settings.TWELVE_DATA_API_KEY,
                    },
                )
                resp.raise_for_status()
                payload = resp.json()

            if payload.get("status") == "error":
                raise ValueError(payload.get("message", "TwelveData error"))

            parsed: List[NormalizedCandle] = []
            for row in payload.get("values", []):
                dt = datetime.fromisoformat(row["datetime"]).replace(tzinfo=timezone.utc)
                parsed.append(
                    NormalizedCandle(
                        timestamp=int(dt.timestamp()),
                        open=float(row["open"]),
                        high=float(row["high"]),
                        low=float(row["low"]),
                        close=float(row["close"]),
                        volume=float(row.get("volume") or 0.0),
                        is_closed=True,
                    )
                )

            normalized, warnings = validate_and_normalize_candles(parsed, timeframe)
            if timeframe == Timeframe.M3:
                warnings.append("TwelveData does not natively serve 3m bars; 5m interval returned.")
            session = get_exchange_session_status(meta.exchange)
            last_dt = datetime.fromtimestamp(normalized[-1].timestamp, tz=timezone.utc) if normalized else None
            status, delay = classify_freshness(last_dt, session, is_simulated=False, provider_delay_seconds=15)
            self.mark_success(status, delay)
            return NormalizedCandleSeries(
                symbol=meta.symbol,
                exchange=meta.exchange,
                timeframe=timeframe,
                provider=self.provider_name,
                status=status,
                session_status=session,
                is_simulated=False,
                candles=normalized[-limit:],
                last_updated=last_dt,
                data_delay_seconds=delay,
                validation_warnings=warnings,
            )
        except Exception as exc:
            self.mark_error(str(exc))
            return self.unavailable_candles(symbol, timeframe, f"Global candle API failed: {exc}")
