"""Authorized NSE & BSE exchange data feed adapter (never scrapes exchange websites)."""

from datetime import datetime, timezone
from typing import List, Optional

from app.core.config import Settings
from app.core.logging import logger
from app.market_data.adapters.base import BaseMarketDataAdapter
from app.market_data.adapters.broker import BrokerApiAdapter
from app.market_data.instruments import get_instrument
from app.market_data.schemas import (
    AdapterCategory,
    MarketBreadthData,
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


class NseBseAdapter(BaseMarketDataAdapter):
    """Adapter for licensed NSE/BSE feeds with clean fallback to configured Broker API."""

    adapter_id = "nse_bse_feed"
    provider_name = "NSE/BSE Authorized Feed"
    category = AdapterCategory.NSE_BSE

    def __init__(self, settings: Settings, broker_adapter: Optional[BrokerApiAdapter] = None) -> None:
        super().__init__(settings=settings, rate_capacity=30, refill_per_second=2.0)
        self.broker_adapter = broker_adapter

    def default_exchange(self) -> str:
        return "NSE"

    def is_configured(self) -> bool:
        has_vendor_feed = bool(self.settings.NSE_BSE_FEED_BASE_URL and self.settings.NSE_BSE_FEED_API_KEY)
        has_broker = bool(self.broker_adapter and self.broker_adapter.is_configured())
        return has_vendor_feed or has_broker

    def missing_requirements(self) -> List[str]:
        if self.is_configured():
            return []
        return [
            "NSE_BSE_FEED_BASE_URL + NSE_BSE_FEED_API_KEY (or configure an authorized Broker API)"
        ]

    async def fetch_quote(self, symbol: str) -> NormalizedQuote:
        if self.settings.NSE_BSE_FEED_BASE_URL and self.settings.NSE_BSE_FEED_API_KEY:
            cache_key = f"nse_bse:quote:{symbol.upper()}"
            cached = self.cache.get(cache_key)
            if cached is not None:
                return cached
            await self.rate_limiter.acquire()
            meta = get_instrument(symbol)
            try:
                headers = {"Authorization": f"Bearer {self.settings.NSE_BSE_FEED_API_KEY}"}
                base = self.settings.NSE_BSE_FEED_BASE_URL.rstrip("/")
                async with self._http_client(headers=headers) as client:
                    resp = await client.get(f"{base}/quotes/{symbol}")
                    resp.raise_for_status()
                    data = resp.json()

                last_price = data.get("last_price")
                prev_close = data.get("previous_close")
                change = (last_price - prev_close) if (last_price is not None and prev_close is not None) else None
                change_pct = ((change / prev_close) * 100.0) if (change is not None and prev_close) else None
                ts = datetime.fromisoformat(data["timestamp"]).astimezone(timezone.utc) if data.get("timestamp") else datetime.now(timezone.utc)
                exchange = meta.exchange if meta else data.get("exchange", "NSE")
                session = get_exchange_session_status(exchange)
                delay_hint = data.get("delay_seconds", 0)
                status, delay = classify_freshness(ts, session, is_simulated=False, provider_delay_seconds=delay_hint)

                quote = NormalizedQuote(
                    symbol=meta.symbol if meta else symbol.upper(),
                    display_name=meta.display_name if meta else symbol.upper(),
                    exchange=exchange,
                    region=meta.region if meta else MarketRegion.INDIA_NSE,
                    asset_class=meta.asset_class if meta else "EQUITY",
                    last_price=last_price,
                    previous_close=prev_close,
                    open_price=data.get("open"),
                    high_price=data.get("high"),
                    low_price=data.get("low"),
                    change=round(change, 4) if change is not None else None,
                    change_percent=round(change_pct, 4) if change_pct is not None else None,
                    volume=data.get("volume"),
                    volume_is_proxy=bool(data.get("volume_is_proxy", False)),
                    volume_source_note=data.get("volume_source_note"),
                    turnover=data.get("turnover"),
                    week_52_high=data.get("week_52_high"),
                    week_52_low=data.get("week_52_low"),
                    pe=data.get("pe"),
                    pb=data.get("pb"),
                    dividend_yield=data.get("dividend_yield"),
                    direction=compute_direction(last_price, prev_close),
                    status=status,
                    session_status=session,
                    is_simulated=False,
                    data_delay_seconds=delay,
                    provider=self.provider_name,
                    verification_url=meta.verification_url if meta else None,
                    timestamp=ts,
                )
                self.cache.set(cache_key, quote)
                self.mark_success(status, delay)
                return quote
            except Exception as exc:
                logger.warning("NSE/BSE vendor feed quote failed for %s: %s", symbol, exc)
                self.mark_error(str(exc))

        if self.broker_adapter and self.broker_adapter.is_configured():
            return await self.broker_adapter.fetch_quote(symbol)

        return self.unavailable_quote(
            symbol,
            "No authorized NSE/BSE vendor feed or broker API configured. Website scraping is intentionally disabled.",
        )

    async def fetch_candles(
        self,
        symbol: str,
        timeframe: Timeframe,
        limit: int = 200,
    ) -> NormalizedCandleSeries:
        if self.settings.NSE_BSE_FEED_BASE_URL and self.settings.NSE_BSE_FEED_API_KEY:
            await self.rate_limiter.acquire()
            meta = get_instrument(symbol)
            try:
                headers = {"Authorization": f"Bearer {self.settings.NSE_BSE_FEED_API_KEY}"}
                base = self.settings.NSE_BSE_FEED_BASE_URL.rstrip("/")
                async with self._http_client(headers=headers) as client:
                    resp = await client.get(
                        f"{base}/candles/{symbol}",
                        params={"timeframe": timeframe.value, "limit": limit},
                    )
                    resp.raise_for_status()
                    payload = resp.json()

                raw_bars = [NormalizedCandle(**bar) for bar in payload.get("candles", [])]
                normalized, warnings = validate_and_normalize_candles(raw_bars, timeframe)
                exchange = meta.exchange if meta else "NSE"
                session = get_exchange_session_status(exchange)
                last_dt = datetime.fromtimestamp(normalized[-1].timestamp, tz=timezone.utc) if normalized else None
                status, delay = classify_freshness(
                    last_dt,
                    session,
                    is_simulated=False,
                    provider_delay_seconds=payload.get("delay_seconds", 0),
                )
                self.mark_success(status, delay)
                return NormalizedCandleSeries(
                    symbol=meta.symbol if meta else symbol.upper(),
                    exchange=exchange,
                    timeframe=timeframe,
                    provider=self.provider_name,
                    status=status,
                    session_status=session,
                    is_simulated=False,
                    volume_is_proxy=bool(payload.get("volume_is_proxy", False)),
                    volume_source_note=payload.get("volume_source_note"),
                    candles=normalized[-limit:],
                    last_updated=last_dt,
                    data_delay_seconds=delay,
                    validation_warnings=warnings,
                )
            except Exception as exc:
                self.mark_error(str(exc))

        if self.broker_adapter and self.broker_adapter.is_configured():
            return await self.broker_adapter.fetch_candles(symbol, timeframe, limit=limit)

        return self.unavailable_candles(
            symbol,
            timeframe,
            "No authorized NSE/BSE feed or broker API configured for historical/intraday candles.",
        )

    async def fetch_breadth(self, exchange: str = "NSE") -> MarketBreadthData:
        if self.settings.NSE_BSE_FEED_BASE_URL and self.settings.NSE_BSE_FEED_API_KEY:
            await self.rate_limiter.acquire()
            try:
                headers = {"Authorization": f"Bearer {self.settings.NSE_BSE_FEED_API_KEY}"}
                base = self.settings.NSE_BSE_FEED_BASE_URL.rstrip("/")
                async with self._http_client(headers=headers) as client:
                    resp = await client.get(f"{base}/breadth/{exchange.upper()}")
                    resp.raise_for_status()
                    data = resp.json()

                adv = data.get("advances")
                dec = data.get("declines")
                ratio = round(adv / dec, 2) if (adv is not None and dec) else None
                ts = datetime.fromisoformat(data["timestamp"]).astimezone(timezone.utc) if data.get("timestamp") else datetime.now(timezone.utc)
                session = get_exchange_session_status(exchange)
                status, _ = classify_freshness(ts, session, is_simulated=False)
                return MarketBreadthData(
                    exchange=exchange.upper(),
                    advances=adv,
                    declines=dec,
                    unchanged=data.get("unchanged"),
                    ad_ratio=ratio,
                    turnover=data.get("turnover"),
                    total_volume=data.get("total_volume"),
                    status=status,
                    provider=self.provider_name,
                    timestamp=ts,
                )
            except Exception as exc:
                self.mark_error(str(exc))

        return MarketBreadthData(
            exchange=exchange.upper(),
            provider=self.provider_name,
            missing_reason="Exchange market breadth requires an authorized NSE/BSE vendor feed.",
        )
