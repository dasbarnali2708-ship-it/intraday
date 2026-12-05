"""India VIX provider adapter and volatility trend classifier (Section 3.4)."""

from typing import List, Literal, Optional

from pydantic import BaseModel

from app.core.config import Settings
from app.market_data.adapters.base import BaseMarketDataAdapter
from app.market_data.adapters.nse_bse import NseBseAdapter
from app.market_data.schemas import (
    AdapterCategory,
    NormalizedCandleSeries,
    NormalizedQuote,
    Timeframe,
)


class IndiaVixAnalysis(BaseModel):
    """India VIX quote with volatility regime classification (never auto-treated as bearish)."""

    quote: NormalizedQuote
    volatility_trend: Literal["RISING_VOLATILITY", "FALLING_VOLATILITY", "STABLE_VOLATILITY", "UNAVAILABLE"]
    interpretation_note: str


def classify_india_vix_trend(
    vix_quote: NormalizedQuote,
    stable_band_pct: float = 2.0,
) -> IndiaVixAnalysis:
    """
    Classify India VIX movement into Rising / Falling / Stable volatility.
    Per Section 3.4: never automatically classify rising VIX as bearish.
    """
    if vix_quote.last_price is None or vix_quote.change_percent is None:
        return IndiaVixAnalysis(
            quote=vix_quote,
            volatility_trend="UNAVAILABLE",
            interpretation_note="India VIX data unavailable.",
        )

    pct = vix_quote.change_percent
    if pct >= stable_band_pct:
        trend: Literal["RISING_VOLATILITY", "FALLING_VOLATILITY", "STABLE_VOLATILITY", "UNAVAILABLE"] = "RISING_VOLATILITY"
        note = (
            f"Implied volatility is rising ({pct:+.2f}%). Expect wider intraday swings and "
            "higher option premiums; directional bias still requires price-action/SMC confirmation."
        )
    elif pct <= -stable_band_pct:
        trend = "FALLING_VOLATILITY"
        note = f"Implied volatility is falling ({pct:+.2f}%), indicating calmer option pricing."
    else:
        trend = "STABLE_VOLATILITY"
        note = f"Implied volatility is stable ({pct:+.2f}%)."

    return IndiaVixAnalysis(quote=vix_quote, volatility_trend=trend, interpretation_note=note)


class IndiaVixAdapter(BaseMarketDataAdapter):
    """Adapter for India VIX via licensed NSE feed or configured Indian Broker API."""

    adapter_id = "india_vix"
    provider_name = "India VIX Provider"
    category = AdapterCategory.INDIA_VIX

    def __init__(self, settings: Settings, nse_bse_adapter: Optional[NseBseAdapter] = None) -> None:
        super().__init__(settings=settings, rate_capacity=20, refill_per_second=1.0)
        self.nse_bse_adapter = nse_bse_adapter

    def default_exchange(self) -> str:
        return "NSE"

    def is_configured(self) -> bool:
        return bool(self.nse_bse_adapter and self.nse_bse_adapter.is_configured())

    def missing_requirements(self) -> List[str]:
        if self.is_configured():
            return []
        return ["NSE_BSE_FEED_BASE_URL + NSE_BSE_FEED_API_KEY (or authorized Broker API for NSE:INDIA VIX)"]

    async def fetch_quote(self, symbol: str = "INDIA VIX") -> NormalizedQuote:
        if self.nse_bse_adapter and self.nse_bse_adapter.is_configured():
            quote = await self.nse_bse_adapter.fetch_quote("INDIA VIX")
            if quote.last_price is not None:
                self.mark_success(quote.status, quote.data_delay_seconds)
            elif quote.missing_reason:
                self.mark_error(quote.missing_reason)
            return quote

        return self.unavailable_quote(
            "INDIA VIX",
            "India VIX requires an authorized NSE feed or configured Indian Broker API.",
        )

    async def fetch_candles(
        self,
        symbol: str,
        timeframe: Timeframe,
        limit: int = 200,
    ) -> NormalizedCandleSeries:
        if self.nse_bse_adapter and self.nse_bse_adapter.is_configured():
            return await self.nse_bse_adapter.fetch_candles("INDIA VIX", timeframe, limit=limit)
        return self.unavailable_candles(
            "INDIA VIX",
            timeframe,
            "India VIX historical candles require an authorized NSE feed or configured Broker API.",
        )
