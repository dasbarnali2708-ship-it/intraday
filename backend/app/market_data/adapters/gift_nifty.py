"""GIFT NIFTY provider adapter and opening gap indication helper (Section 3.3)."""

from datetime import datetime, timezone
from typing import List, Literal, Optional

from pydantic import BaseModel

from app.core.config import Settings
from app.market_data.adapters.base import BaseMarketDataAdapter
from app.market_data.instruments import get_instrument
from app.market_data.schemas import (
    AdapterCategory,
    DataStatus,
    MarketRegion,
    MarketSessionStatus,
    NormalizedCandleSeries,
    NormalizedQuote,
    Timeframe,
)
from app.market_data.sessions import get_exchange_session_status
from app.market_data.validation import classify_freshness, compute_direction


class GiftNiftyAnalysis(BaseModel):
    """GIFT NIFTY quote paired with non-guaranteed opening indication vs NIFTY 50 close."""

    quote: NormalizedQuote
    nifty_previous_close: Optional[float] = None
    implied_gap_points: Optional[float] = None
    implied_gap_percent: Optional[float] = None
    opening_indication: Literal["POSSIBLE_GAP_UP", "POSSIBLE_GAP_DOWN", "FLAT_OPENING", "UNAVAILABLE"]
    disclaimer: str = (
        "GIFT NIFTY is an indicative offshore futures reference only and does not guarantee "
        "the actual NSE NIFTY 50 opening price."
    )


def evaluate_gift_nifty_opening(
    gift_quote: NormalizedQuote,
    nifty_prev_close: Optional[float],
    flat_threshold_pct: float = 0.15,
) -> GiftNiftyAnalysis:
    """Compare GIFT NIFTY against previous NIFTY 50 close without treating it as a guaranteed prediction."""
    if gift_quote.last_price is None or nifty_prev_close is None or nifty_prev_close <= 0:
        return GiftNiftyAnalysis(
            quote=gift_quote,
            nifty_previous_close=nifty_prev_close,
            opening_indication="UNAVAILABLE",
        )

    gap_pts = round(gift_quote.last_price - nifty_prev_close, 2)
    gap_pct = round((gap_pts / nifty_prev_close) * 100.0, 2)
    if gap_pct >= flat_threshold_pct:
        indication: Literal["POSSIBLE_GAP_UP", "POSSIBLE_GAP_DOWN", "FLAT_OPENING", "UNAVAILABLE"] = "POSSIBLE_GAP_UP"
    elif gap_pct <= -flat_threshold_pct:
        indication = "POSSIBLE_GAP_DOWN"
    else:
        indication = "FLAT_OPENING"

    return GiftNiftyAnalysis(
        quote=gift_quote,
        nifty_previous_close=nifty_prev_close,
        implied_gap_points=gap_pts,
        implied_gap_percent=gap_pct,
        opening_indication=indication,
    )


class GiftNiftyAdapter(BaseMarketDataAdapter):
    """Adapter for authorized GIFT NIFTY (NSE IX) data providers."""

    adapter_id = "gift_nifty"
    provider_name = "GIFT NIFTY Authorized Feed"
    category = AdapterCategory.GIFT_NIFTY

    def __init__(self, settings: Settings) -> None:
        super().__init__(settings=settings, rate_capacity=20, refill_per_second=1.0)

    def default_exchange(self) -> str:
        return "NSEIX"

    def is_configured(self) -> bool:
        return bool(self.settings.GIFT_NIFTY_FEED_BASE_URL and self.settings.GIFT_NIFTY_FEED_API_KEY)

    def missing_requirements(self) -> List[str]:
        if self.is_configured():
            return []
        return ["GIFT_NIFTY_FEED_BASE_URL + GIFT_NIFTY_FEED_API_KEY"]

    async def fetch_quote(self, symbol: str = "GIFT NIFTY") -> NormalizedQuote:
        if not self.is_configured():
            return self.unavailable_quote(
                "GIFT NIFTY",
                "GIFT NIFTY authorized feed is not configured (GIFT_NIFTY_FEED_BASE_URL / GIFT_NIFTY_FEED_API_KEY).",
            )

        cache_key = "gift_nifty:quote"
        cached = self.cache.get(cache_key)
        if cached is not None:
            return cached

        await self.rate_limiter.acquire()
        meta = get_instrument("GIFT NIFTY")
        try:
            headers = {"Authorization": f"Bearer {self.settings.GIFT_NIFTY_FEED_API_KEY}"}
            base = self.settings.GIFT_NIFTY_FEED_BASE_URL.rstrip("/")
            async with self._http_client(headers=headers) as client:
                resp = await client.get(f"{base}/gift-nifty")
                resp.raise_for_status()
                data = resp.json()

            last_price = float(data["last_price"]) if data.get("last_price") is not None else None
            prev_close = float(data["previous_close"]) if data.get("previous_close") is not None else None
            change = (last_price - prev_close) if (last_price is not None and prev_close is not None) else None
            pct = ((change / prev_close) * 100.0) if (change is not None and prev_close) else None
            ts = datetime.fromisoformat(data["timestamp"]).astimezone(timezone.utc) if data.get("timestamp") else datetime.now(timezone.utc)
            session = get_exchange_session_status("NSEIX")
            status, delay = classify_freshness(ts, session, is_simulated=False, provider_delay_seconds=data.get("delay_seconds", 0))

            quote = NormalizedQuote(
                symbol="GIFT NIFTY",
                display_name="GIFT NIFTY",
                exchange="NSEIX",
                region=MarketRegion.INDIA_GIFT,
                asset_class="FUTURES",
                last_price=last_price,
                previous_close=prev_close,
                open_price=data.get("open"),
                high_price=data.get("high"),
                low_price=data.get("low"),
                change=round(change, 4) if change is not None else None,
                change_percent=round(pct, 4) if pct is not None else None,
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
            self.mark_error(str(exc))
            return self.unavailable_quote("GIFT NIFTY", f"GIFT NIFTY API error: {exc}")

    async def fetch_candles(
        self,
        symbol: str,
        timeframe: Timeframe,
        limit: int = 200,
    ) -> NormalizedCandleSeries:
        return self.unavailable_candles(
            "GIFT NIFTY",
            timeframe,
            "GIFT NIFTY intraday candles require an authorized NSE IX historical feed.",
        )
