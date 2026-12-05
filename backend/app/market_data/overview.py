"""Market overview aggregation services for Global, NSE, BSE, and Dashboard views."""

import asyncio
from datetime import datetime, timezone
from typing import Any, Callable, Coroutine, Dict, List, Literal, Optional

from pydantic import BaseModel, Field

from app.market_data.adapters.gift_nifty import GiftNiftyAnalysis, evaluate_gift_nifty_opening
from app.market_data.adapters.india_vix import IndiaVixAnalysis, classify_india_vix_trend
from app.market_data.cache import TTLCache
from app.market_data.instruments import INSTRUMENT_CATALOG
from app.market_data.registry import DataSourceRegistry
from app.market_data.schemas import (
    DataSourceHealth,
    MarketBreadthData,
    MarketRegion,
    MarketSessionStatus,
    NormalizedQuote,
)
from app.market_data.sessions import get_exchange_session_status

_overview_cache = TTLCache(default_ttl_seconds=12)
_overview_inflight: Dict[str, asyncio.Future] = {}


async def _coalesced_overview(
    registry: DataSourceRegistry,
    kind: str,
    builder: Callable[[], Coroutine[Any, Any, Any]],
) -> Any:
    key = f"{id(registry)}:{getattr(registry, 'state_version', 0)}:{kind}"
    cached = _overview_cache.get(key)
    if cached is not None:
        return cached

    existing = _overview_inflight.get(key)
    if existing is not None:
        return await existing

    loop = asyncio.get_running_loop()
    fut: asyncio.Future = loop.create_future()
    _overview_inflight[key] = fut
    try:
        result = await builder()
        ttl = 60 if get_exchange_session_status("NSE") == MarketSessionStatus.CLOSED else 12
        _overview_cache.set(key, result, ttl_seconds=ttl)
        fut.set_result(result)
        return result
    except Exception as exc:
        if not fut.done():
            fut.set_exception(exc)
        raise
    finally:
        _overview_inflight.pop(key, None)


def _with_tracked_breadth(breadth: MarketBreadthData, equities: List[NormalizedQuote]) -> MarketBreadthData:
    valid = [q for q in equities if q.last_price is not None and q.change_percent is not None]
    if not valid:
        return breadth
    adv = sum(1 for q in valid if (q.change_percent or 0) > 0)
    dec = sum(1 for q in valid if (q.change_percent or 0) < 0)
    return breadth.model_copy(
        update={
            "tracked_advances": adv,
            "tracked_declines": dec,
            "tracked_count": len(valid),
        }
    )

GlobalSentiment = Literal["POSITIVE", "NEGATIVE", "MIXED", "UNAVAILABLE"]


class GlobalMarketsOverview(BaseModel):
    """Aggregated US, Asian, and European market overview (Section 3.1)."""

    us_markets: List[NormalizedQuote]
    asian_markets: List[NormalizedQuote]
    european_markets: List[NormalizedQuote]
    sentiment: GlobalSentiment
    sentiment_basis: str
    positive_count: int = 0
    negative_count: int = 0
    neutral_count: int = 0
    unavailable_count: int = 0
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class MarketMovers(BaseModel):
    """Top gainers, top losers, and most active equities from monitored universe."""

    top_gainers: List[NormalizedQuote] = Field(default_factory=list)
    top_losers: List[NormalizedQuote] = Field(default_factory=list)
    most_active: List[NormalizedQuote] = Field(default_factory=list)
    note: Optional[str] = None


class NseOverview(BaseModel):
    """NSE India overview (Section 3.2)."""

    indices: List[NormalizedQuote]
    india_vix: IndiaVixAnalysis
    breadth: MarketBreadthData
    movers: MarketMovers
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class BseOverview(BaseModel):
    """BSE India overview (Section 3.5)."""

    indices: List[NormalizedQuote]
    breadth: MarketBreadthData
    movers: MarketMovers
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class DashboardSnapshot(BaseModel):
    """Unified institutional dashboard snapshot."""

    global_markets: GlobalMarketsOverview
    nse: NseOverview
    bse: BseOverview
    gift_nifty: GiftNiftyAnalysis
    sources: List[DataSourceHealth]
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


def compute_global_sentiment(quotes: List[NormalizedQuote]) -> tuple[GlobalSentiment, str, int, int, int, int]:
    """
    Compute overall global market sentiment (POSITIVE / NEGATIVE / MIXED / UNAVAILABLE)
    excluding volatility indices (VIX) from directional equity count.
    """
    equity_indices = [q for q in quotes if q.asset_class != "VOLATILITY"]
    pos = sum(1 for q in equity_indices if q.last_price is not None and q.direction == "BULLISH")
    neg = sum(1 for q in equity_indices if q.last_price is not None and q.direction == "BEARISH")
    neu = sum(1 for q in equity_indices if q.last_price is not None and q.direction == "NEUTRAL")
    unavail = sum(1 for q in equity_indices if q.last_price is None)
    available = pos + neg + neu

    if available == 0:
        return (
            "UNAVAILABLE",
            "No live or delayed global index quotes are currently available.",
            pos,
            neg,
            neu,
            unavail,
        )

    if pos >= max(1, int(available * 0.65)) and neg == 0:
        sentiment: GlobalSentiment = "POSITIVE"
    elif neg >= max(1, int(available * 0.65)) and pos == 0:
        sentiment = "NEGATIVE"
    elif pos > neg * 2 and pos >= 2:
        sentiment = "POSITIVE"
    elif neg > pos * 2 and neg >= 2:
        sentiment = "NEGATIVE"
    else:
        sentiment = "MIXED"

    basis = f"{pos} bullish, {neg} bearish, {neu} neutral across {available} active global indices ({unavail} unavailable)."
    return sentiment, basis, pos, neg, neu, unavail


def _extract_movers(quotes: List[NormalizedQuote], exchange: str) -> MarketMovers:
    valid = [q for q in quotes if q.last_price is not None and q.change_percent is not None]
    if not valid:
        return MarketMovers(
            note=f"No {exchange} equity quotes available to rank gainers/losers/most active."
        )
    gainers = sorted([q for q in valid if (q.change_percent or 0) > 0], key=lambda q: q.change_percent or 0, reverse=True)[:5]
    losers = sorted([q for q in valid if (q.change_percent or 0) < 0], key=lambda q: q.change_percent or 0)[:5]
    active = sorted([q for q in valid if q.volume is not None], key=lambda q: q.volume or 0, reverse=True)[:5]
    return MarketMovers(top_gainers=gainers, top_losers=losers, most_active=active)


async def build_global_overview(registry: DataSourceRegistry) -> GlobalMarketsOverview:
    async def _build() -> GlobalMarketsOverview:
        us_symbols = ["DOW JONES", "S&P 500", "NASDAQ", "RUSSELL 2000", "VIX"]
        asia_symbols = ["NIKKEI 225", "HANG SENG", "SHANGHAI COMPOSITE", "KOSPI", "GIFT NIFTY"]
        eu_symbols = ["DAX", "FTSE 100", "CAC 40"]

        us_quotes, asia_quotes, eu_quotes = await asyncio.gather(
            registry.get_quotes(us_symbols),
            registry.get_quotes(asia_symbols),
            registry.get_quotes(eu_symbols),
        )

        sentiment, basis, pos, neg, neu, unavail = compute_global_sentiment(us_quotes + asia_quotes + eu_quotes)
        return GlobalMarketsOverview(
            us_markets=us_quotes,
            asian_markets=asia_quotes,
            european_markets=eu_quotes,
            sentiment=sentiment,
            sentiment_basis=basis,
            positive_count=pos,
            negative_count=neg,
            neutral_count=neu,
            unavailable_count=unavail,
        )

    return await _coalesced_overview(registry, "global", _build)


async def build_nse_overview(registry: DataSourceRegistry) -> NseOverview:
    async def _build() -> NseOverview:
        index_symbols = ["NIFTY 50", "BANK NIFTY", "FINNIFTY", "NIFTY MIDCAP SELECT", "NIFTY NEXT 50"]
        equity_symbols = [
            item.symbol
            for item in INSTRUMENT_CATALOG
            if item.region == MarketRegion.INDIA_NSE and item.asset_class == "EQUITY"
        ]
        indices, equities, vix_quote, breadth = await asyncio.gather(
            registry.get_quotes(index_symbols),
            registry.get_quotes(equity_symbols),
            registry.get_quote("INDIA VIX"),
            registry.get_breadth("NSE"),
        )

        return NseOverview(
            indices=indices,
            india_vix=classify_india_vix_trend(vix_quote),
            breadth=_with_tracked_breadth(breadth, equities),
            movers=_extract_movers(equities, "NSE"),
        )

    return await _coalesced_overview(registry, "nse", _build)


async def build_bse_overview(registry: DataSourceRegistry) -> BseOverview:
    async def _build() -> BseOverview:
        index_symbols = ["SENSEX", "BANKEX"]
        equity_symbols = [
            item.symbol
            for item in INSTRUMENT_CATALOG
            if item.region == MarketRegion.INDIA_BSE and item.asset_class == "EQUITY"
        ]
        indices, equities, breadth = await asyncio.gather(
            registry.get_quotes(index_symbols),
            registry.get_quotes(equity_symbols),
            registry.get_breadth("BSE"),
        )

        return BseOverview(
            indices=indices,
            breadth=_with_tracked_breadth(breadth, equities),
            movers=_extract_movers(equities, "BSE"),
        )

    return await _coalesced_overview(registry, "bse", _build)


async def build_dashboard_snapshot(registry: DataSourceRegistry) -> DashboardSnapshot:
    async def _build() -> DashboardSnapshot:
        global_ov, nse_ov, bse_ov = await asyncio.gather(
            build_global_overview(registry),
            build_nse_overview(registry),
            build_bse_overview(registry),
        )
        gift_quote = next(
            (q for q in global_ov.asian_markets if q.symbol == "GIFT NIFTY"),
            await registry.get_quote("GIFT NIFTY"),
        )
        nifty_quote = next((q for q in nse_ov.indices if q.symbol == "NIFTY 50"), None)
        gift_analysis = evaluate_gift_nifty_opening(
            gift_quote,
            nifty_quote.previous_close if nifty_quote else None,
        )

        return DashboardSnapshot(
            global_markets=global_ov,
            nse=nse_ov,
            bse=bse_ov,
            gift_nifty=gift_analysis,
            sources=registry.get_all_health(),
        )

    return await _coalesced_overview(registry, "dashboard", _build)
