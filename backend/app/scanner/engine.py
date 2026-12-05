"""Shared NSE/BSE Intraday Stock Scanner reusing the main chart analysis engine (Section 13)."""

from datetime import datetime, timezone
from typing import Dict, List, Literal, Optional
from zoneinfo import ZoneInfo

from pydantic import BaseModel, Field

from app.analysis.chart_service import ChartAnalysisResponse, analyze_candle_series, fetch_and_analyze_chart
from app.market_data.instruments import INSTRUMENT_CATALOG
from app.market_data.registry import DataSourceRegistry
from app.market_data.schemas import DataStatus, MarketRegion, MarketSessionStatus, NormalizedCandle, Timeframe

IST = ZoneInfo("Asia/Kolkata")

ScannerCategory = Literal[
    "ALL",
    "BULLISH",
    "BEARISH",
    "LIQUIDITY_SWEEP",
    "HIGH_MOMENTUM",
    "VOLUME_BREAKOUT",
    "SMC_BREAKOUT",
    "REVERSAL",
]


class ScannerFilterCriteria(BaseModel):
    """All Section 13 scanner filters."""

    exchange: Literal["ALL", "NSE", "BSE"] = "ALL"
    timeframe: Timeframe = Timeframe.M5
    category: ScannerCategory = "ALL"
    ema_crossover: Optional[Literal["BULLISH", "BEARISH"]] = None
    ema_200_position: Optional[Literal["ABOVE", "BELOW"]] = None
    rsi_min: Optional[float] = Field(default=None, ge=0.0, le=100.0)
    rsi_max: Optional[float] = Field(default=None, ge=0.0, le=100.0)
    min_relative_volume: Optional[float] = Field(default=None, ge=0.0)
    require_volume_breakout: bool = False
    require_vwap_breakout: Optional[Literal["ABOVE", "BELOW"]] = None
    require_bos: bool = False
    require_choch: bool = False
    require_bsl_sweep: bool = False
    require_ssl_sweep: bool = False
    require_ob_reaction: bool = False
    require_fvg_reaction: bool = False
    require_support_breakdown: bool = False
    require_resistance_breakout: bool = False
    require_pdh_breakout: bool = False
    require_pdl_breakdown: bool = False


class ScannerHit(BaseModel):
    """Single scanned instrument result derived from the shared analysis engine."""

    symbol: str
    display_name: str
    exchange: str
    timeframe: Timeframe
    status: DataStatus
    last_price: Optional[float] = None
    vwap: Optional[float] = None
    rsi: Optional[float] = None
    relative_volume: Optional[float] = None
    ema_trend: str = "UNAVAILABLE"
    market_structure: str = "NEUTRAL"
    combined_bias: str = "UNAVAILABLE"
    matched_signals: List[str] = Field(default_factory=list)
    categories: List[ScannerCategory] = Field(default_factory=list)
    missing_reason: Optional[str] = None


class ScannerResponse(BaseModel):
    timeframe: Timeframe
    total_scanned: int
    available_count: int
    matched_count: int
    results: List[ScannerHit]
    unavailable_symbols: List[str] = Field(default_factory=list)


def compute_session_vwap(candles: List[NormalizedCandle]) -> Optional[float]:
    """Compute cumulative session VWAP on the latest IST trading day."""
    if not candles:
        return None
    latest_day = datetime.fromtimestamp(candles[-1].timestamp, tz=timezone.utc).astimezone(IST).date()
    tp_vol = 0.0
    total_vol = 0.0
    for c in candles:
        c_day = datetime.fromtimestamp(c.timestamp, tz=timezone.utc).astimezone(IST).date()
        if c_day != latest_day:
            continue
        if c.volume <= 0:
            continue
        typical = (c.high + c.low + c.close) / 3.0
        tp_vol += typical * c.volume
        total_vol += c.volume
    if total_vol <= 0:
        return None
    return round(tp_vol / total_vol, 2)


def evaluate_scanner_item(
    analysis: ChartAnalysisResponse,
    display_name: str,
    filters: ScannerFilterCriteria,
) -> Optional[ScannerHit]:
    """Evaluate one instrument's shared ChartAnalysisResponse against scanner filters & categories."""
    if not analysis.candles or not analysis.indicators or not analysis.smc:
        return None

    last_bar = analysis.candles[-1]
    ind = analysis.indicators
    smc = analysis.smc
    sr = analysis.support_resistance
    liq = analysis.liquidity
    vwap = compute_session_vwap(analysis.candles)

    signals: List[str] = []
    cats: List[ScannerCategory] = []

    ema_bull = ind.ema_summary.short_term_momentum == "BULLISH"
    ema_bear = ind.ema_summary.short_term_momentum == "BEARISH"
    above_200 = (
        ind.ema_summary.ema_trend_current is not None and last_bar.close > ind.ema_summary.ema_trend_current
    )
    below_200 = (
        ind.ema_summary.ema_trend_current is not None and last_bar.close < ind.ema_summary.ema_trend_current
    )
    rsi_val = ind.rsi_summary.current
    rvol = ind.volume_summary.relative_volume
    vol_break = ind.volume_summary.breakout_status in {"BREAKOUT_CONFIRMED", "BREAKDOWN_CONFIRMED"}
    vwap_above = vwap is not None and last_bar.close > vwap
    vwap_below = vwap is not None and last_bar.close < vwap
    has_bos = len(smc.bos_events) > 0
    has_choch = len([c for c in smc.choch_events if c.status == "CONFIRMED"]) > 0
    has_bsl_sweep = bool(
        liq and any(s.sweep_type == "BSL_SWEEP" and s.confirmation_status != "FAILED" for s in liq.sweeps)
    )
    has_ssl_sweep = bool(
        liq and any(s.sweep_type == "SSL_SWEEP" and s.confirmation_status != "FAILED" for s in liq.sweeps)
    )
    ob_react = any(
        ob.status == "FRESH" and ob.low <= last_bar.high and ob.high >= last_bar.low
        for ob in smc.order_blocks
    )
    fvg_react = any(
        f.status != "FILLED" and f.bottom <= last_bar.high and f.top >= last_bar.low
        for f in smc.fvgs
    )
    res_break = bool(sr and sr.nearest_resistance is not None and last_bar.close > sr.nearest_resistance)
    sup_break = bool(sr and sr.nearest_support is not None and last_bar.close < sr.nearest_support)
    pdh_break = bool(sr and sr.pdh is not None and last_bar.close > sr.pdh)
    pdl_break = bool(sr and sr.pdl is not None and last_bar.close < sr.pdl)

    if ema_bull:
        signals.append("EMA 9 > 15")
    elif ema_bear:
        signals.append("EMA 9 < 15")
    if vwap_above:
        signals.append("Above VWAP")
    elif vwap_below:
        signals.append("Below VWAP")
    if vol_break:
        signals.append(ind.volume_summary.breakout_status.replace("_", " "))
    if has_bos:
        signals.append(f"BOS ({smc.bos_events[-1].direction})")
    if has_choch:
        signals.append("CHoCH Confirmed")
    if has_bsl_sweep:
        signals.append("BSL Sweep")
    if has_ssl_sweep:
        signals.append("SSL Sweep")
    if ob_react:
        signals.append("Order Block Reaction")
    if fvg_react:
        signals.append("FVG Reaction")
    if pdh_break:
        signals.append("PDH Breakout")
    if pdl_break:
        signals.append("PDL Breakdown")

    # Category classification
    comb_bias = analysis.combined_analysis.final_analysis if analysis.combined_analysis else "NEUTRAL"
    if "BULLISH" in comb_bias:
        cats.append("BULLISH")
    if "BEARISH" in comb_bias:
        cats.append("BEARISH")
    if has_bsl_sweep or has_ssl_sweep:
        cats.append("LIQUIDITY_SWEEP")
    if (rsi_val is not None and (rsi_val >= 60 or rsi_val <= 40)) and (rvol is not None and rvol >= 1.2):
        cats.append("HIGH_MOMENTUM")
    if vol_break:
        cats.append("VOLUME_BREAKOUT")
    if has_bos:
        cats.append("SMC_BREAKOUT")
    if has_choch or ((has_bsl_sweep or has_ssl_sweep) and (ob_react or fvg_react)):
        cats.append("REVERSAL")

    # Apply filters
    if filters.category != "ALL" and filters.category not in cats:
        return None
    if filters.ema_crossover == "BULLISH" and not ema_bull:
        return None
    if filters.ema_crossover == "BEARISH" and not ema_bear:
        return None
    if filters.ema_200_position == "ABOVE" and not above_200:
        return None
    if filters.ema_200_position == "BELOW" and not below_200:
        return None
    if filters.rsi_min is not None and (rsi_val is None or rsi_val < filters.rsi_min):
        return None
    if filters.rsi_max is not None and (rsi_val is None or rsi_val > filters.rsi_max):
        return None
    if filters.min_relative_volume is not None and (rvol is None or rvol < filters.min_relative_volume):
        return None
    if filters.require_volume_breakout and not vol_break:
        return None
    if filters.require_vwap_breakout == "ABOVE" and not vwap_above:
        return None
    if filters.require_vwap_breakout == "BELOW" and not vwap_below:
        return None
    if filters.require_bos and not has_bos:
        return None
    if filters.require_choch and not has_choch:
        return None
    if filters.require_bsl_sweep and not has_bsl_sweep:
        return None
    if filters.require_ssl_sweep and not has_ssl_sweep:
        return None
    if filters.require_ob_reaction and not ob_react:
        return None
    if filters.require_fvg_reaction and not fvg_react:
        return None
    if filters.require_support_breakdown and not sup_break:
        return None
    if filters.require_resistance_breakout and not res_break:
        return None
    if filters.require_pdh_breakout and not pdh_break:
        return None
    if filters.require_pdl_breakdown and not pdl_break:
        return None

    return ScannerHit(
        symbol=analysis.symbol,
        display_name=display_name,
        exchange=analysis.exchange,
        timeframe=analysis.timeframe,
        status=analysis.status,
        last_price=last_bar.close,
        vwap=vwap,
        rsi=rsi_val,
        relative_volume=rvol,
        ema_trend=ind.ema_summary.ema_trend_label,
        market_structure=smc.market_structure,
        combined_bias=comb_bias,
        matched_signals=signals,
        categories=cats,
    )


async def run_stock_scanner(
    registry: DataSourceRegistry,
    filters: ScannerFilterCriteria,
    custom_series: Optional[Dict[str, List[NormalizedCandle]]] = None,
) -> ScannerResponse:
    """Scan NSE/BSE equities via the shared chart analysis engine."""
    equities = [
        item
        for item in INSTRUMENT_CATALOG
        if item.region in {MarketRegion.INDIA_NSE, MarketRegion.INDIA_BSE}
        and item.asset_class == "EQUITY"
        and (filters.exchange == "ALL" or item.exchange == filters.exchange)
    ]

    results: List[ScannerHit] = []
    unavailable: List[str] = []
    available_count = 0

    for item in equities:
        if custom_series and item.symbol in custom_series:
            analysis = analyze_candle_series(
                symbol=item.symbol,
                exchange=item.exchange,
                timeframe=filters.timeframe,
                provider="Imported Historical Dataset",
                status=DataStatus.DEMO_DATA,
                session_status=MarketSessionStatus.CLOSED,
                candles=custom_series[item.symbol],
                is_simulated=True,
            )
        else:
            analysis = await fetch_and_analyze_chart(registry, item.symbol, timeframe=filters.timeframe, limit=250)

        if not analysis.candles:
            unavailable.append(item.symbol)
            continue

        available_count += 1
        hit = evaluate_scanner_item(analysis, item.display_name, filters)
        if hit is not None:
            results.append(hit)

    return ScannerResponse(
        timeframe=filters.timeframe,
        total_scanned=len(equities),
        available_count=available_count,
        matched_count=len(results),
        results=results,
        unavailable_symbols=unavailable,
    )
