"""Shared chart analysis service unifying candles, indicators, and Support/Resistance."""

from typing import List, Optional

from pydantic import BaseModel, Field

from app.analysis.combined import CombinedAnalysisSummary, build_combined_analysis
from app.analysis.indicators import TechnicalIndicatorsOutput, compute_all_indicators
from app.analysis.liquidity import LiquidityAnalysisOutput, compute_liquidity_analysis
from app.analysis.smc import SmcAnalysisOutput, SmcConfig, compute_smc_analysis
from app.analysis.support_resistance import SupportResistanceOutput, compute_support_resistance
from app.market_data.registry import DataSourceRegistry
from app.market_data.schemas import DataStatus, MarketSessionStatus, NormalizedCandle, Timeframe
from app.market_data.validation import validate_and_normalize_candles


class ChartIndicatorParams(BaseModel):
    ema_fast_period: int = Field(default=9, ge=2, le=100)
    ema_mid_period: int = Field(default=15, ge=2, le=200)
    ema_trend_period: int = Field(default=200, ge=10, le=500)
    rsi_period: int = Field(default=14, ge=2, le=50)
    rsi_overbought: float = Field(default=70.0, ge=50.0, le=95.0)
    rsi_oversold: float = Field(default=30.0, ge=5.0, le=50.0)
    swing_left: int = Field(default=2, ge=1, le=10)
    swing_right: int = Field(default=2, ge=1, le=10)


class ChartPreferences(BaseModel):
    """Persisted chart control panel preferences (Section 11)."""

    show_ema_fast: bool = True
    show_ema_mid: bool = True
    show_ema_trend: bool = True
    show_rsi: bool = True
    show_volume: bool = True
    show_bos: bool = True
    show_choch: bool = True
    show_order_blocks: bool = True
    show_fvg: bool = True
    show_liquidity_sweep: bool = True
    show_bsl: bool = True
    show_ssl: bool = True
    show_equal_highs: bool = True
    show_equal_lows: bool = True
    show_premium_discount: bool = True
    show_support: bool = True
    show_resistance: bool = True
    show_pdh_pdl: bool = True
    ema_fast_color: str = "#38bdf8"
    ema_mid_color: str = "#f59e0b"
    ema_trend_color: str = "#a855f7"
    params: ChartIndicatorParams = Field(default_factory=ChartIndicatorParams)


class ChartComputeRequest(BaseModel):
    """Compute indicators & S/R on caller-supplied historical/imported candles."""

    symbol: str = "CUSTOM"
    exchange: str = "NSE"
    timeframe: Timeframe = Timeframe.M5
    candles: List[NormalizedCandle]
    is_simulated: bool = True
    volume_is_proxy: bool = False
    volume_source_note: Optional[str] = None
    params: ChartIndicatorParams = Field(default_factory=ChartIndicatorParams)


class ChartAnalysisResponse(BaseModel):
    """Complete normalized chart payload returned by /api/analysis/chart/*."""

    symbol: str
    exchange: str
    timeframe: Timeframe
    provider: str
    status: DataStatus
    session_status: MarketSessionStatus
    is_simulated: bool
    volume_is_proxy: bool
    volume_source_note: Optional[str] = None
    candles: List[NormalizedCandle]
    indicators: Optional[TechnicalIndicatorsOutput] = None
    support_resistance: Optional[SupportResistanceOutput] = None
    smc: Optional[SmcAnalysisOutput] = None
    liquidity: Optional[LiquidityAnalysisOutput] = None
    combined_analysis: Optional[CombinedAnalysisSummary] = None
    validation_warnings: List[str] = Field(default_factory=list)
    missing_reason: Optional[str] = None


def analyze_candle_series(
    symbol: str,
    exchange: str,
    timeframe: Timeframe,
    provider: str,
    status: DataStatus,
    session_status: MarketSessionStatus,
    candles: List[NormalizedCandle],
    is_simulated: bool = False,
    volume_is_proxy: bool = False,
    volume_source_note: Optional[str] = None,
    validation_warnings: Optional[List[str]] = None,
    missing_reason: Optional[str] = None,
    params: Optional[ChartIndicatorParams] = None,
) -> ChartAnalysisResponse:
    """Run shared indicators + auto S/R on validated candles."""
    p = params or ChartIndicatorParams()
    cleaned, extra_warnings = validate_and_normalize_candles(candles, timeframe)
    all_warnings = list(validation_warnings or []) + [
        w for w in extra_warnings if w not in (validation_warnings or [])
    ]

    indicators = (
        compute_all_indicators(
            cleaned,
            ema_fast_period=p.ema_fast_period,
            ema_mid_period=p.ema_mid_period,
            ema_trend_period=p.ema_trend_period,
            rsi_period=p.rsi_period,
            rsi_overbought=p.rsi_overbought,
            rsi_oversold=p.rsi_oversold,
            volume_is_proxy=volume_is_proxy,
            volume_source_note=volume_source_note,
        )
        if cleaned
        else None
    )
    sr = compute_support_resistance(cleaned) if cleaned else None
    smc = (
        compute_smc_analysis(cleaned, SmcConfig(swing_left=p.swing_left, swing_right=p.swing_right))
        if cleaned
        else None
    )
    liquidity = (
        compute_liquidity_analysis(cleaned, smc, sr=sr, symbol=symbol, timeframe=timeframe)
        if (cleaned and smc)
        else None
    )
    combined = build_combined_analysis(indicators, smc, sr, liquidity=liquidity) if cleaned else None

    return ChartAnalysisResponse(
        symbol=symbol,
        exchange=exchange,
        timeframe=timeframe,
        provider=provider,
        status=status,
        session_status=session_status,
        is_simulated=is_simulated,
        volume_is_proxy=volume_is_proxy,
        volume_source_note=volume_source_note,
        candles=cleaned,
        indicators=indicators,
        support_resistance=sr,
        smc=smc,
        liquidity=liquidity,
        combined_analysis=combined,
        validation_warnings=all_warnings,
        missing_reason=missing_reason,
    )


async def fetch_and_analyze_chart(
    registry: DataSourceRegistry,
    symbol: str,
    timeframe: Timeframe,
    limit: int = 300,
    params: Optional[ChartIndicatorParams] = None,
) -> ChartAnalysisResponse:
    """Fetch candles from DataSourceRegistry and run shared chart analysis."""
    series = await registry.get_candles(symbol, timeframe=timeframe, limit=limit)
    return analyze_candle_series(
        symbol=series.symbol,
        exchange=series.exchange,
        timeframe=series.timeframe,
        provider=series.provider,
        status=series.status,
        session_status=series.session_status,
        candles=series.candles,
        is_simulated=series.is_simulated,
        volume_is_proxy=series.volume_is_proxy,
        volume_source_note=series.volume_source_note,
        validation_warnings=series.validation_warnings,
        missing_reason=series.missing_reason,
        params=params,
    )
