"""REST endpoints for chart analysis, technical indicators, S/R, and persisted chart settings."""

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.orm import Session

from app.analysis.chart_service import (
    ChartAnalysisResponse,
    ChartComputeRequest,
    ChartIndicatorParams,
    ChartPreferences,
    analyze_candle_series,
    fetch_and_analyze_chart,
)
from app.db.base import get_db
from app.db.models import UserSetting
from app.market_data.schemas import DataStatus, MarketSessionStatus, Timeframe

router = APIRouter(prefix="/api", tags=["chart-analysis"])

CHART_PREFS_KEY = "chart_preferences"


@router.get("/analysis/chart/{symbol}", response_model=ChartAnalysisResponse)
async def get_chart_analysis(
    symbol: str,
    request: Request,
    timeframe: Timeframe = Query(default=Timeframe.M5),
    limit: int = Query(default=300, ge=20, le=1000),
    ema_fast: int = Query(default=9, ge=2, le=100),
    ema_mid: int = Query(default=15, ge=2, le=200),
    ema_trend: int = Query(default=200, ge=10, le=500),
    rsi_period: int = Query(default=14, ge=2, le=50),
    rsi_overbought: float = Query(default=70.0, ge=50.0, le=95.0),
    rsi_oversold: float = Query(default=30.0, ge=5.0, le=50.0),
    swing_left: int = Query(default=2, ge=1, le=10),
    swing_right: int = Query(default=2, ge=1, le=10),
) -> ChartAnalysisResponse:
    """Fetch candles via DataSourceRegistry and compute EMA, RSI, Volume, Auto S/R, and SMC."""
    params = ChartIndicatorParams(
        ema_fast_period=ema_fast,
        ema_mid_period=ema_mid,
        ema_trend_period=ema_trend,
        rsi_period=rsi_period,
        rsi_overbought=rsi_overbought,
        rsi_oversold=rsi_oversold,
        swing_left=swing_left,
        swing_right=swing_right,
    )
    return await fetch_and_analyze_chart(
        request.app.state.registry,
        symbol=symbol,
        timeframe=timeframe,
        limit=limit,
        params=params,
    )


@router.post("/analysis/chart/compute", response_model=ChartAnalysisResponse)
async def compute_chart_from_candles(body: ChartComputeRequest) -> ChartAnalysisResponse:
    """Compute indicators & Auto S/R on user-imported historical candles (labeled DEMO DATA when simulated)."""
    status = DataStatus.DEMO_DATA if body.is_simulated else DataStatus.DELAYED_DATA
    return analyze_candle_series(
        symbol=body.symbol.upper(),
        exchange=body.exchange.upper(),
        timeframe=body.timeframe,
        provider="Imported Historical Dataset",
        status=status,
        session_status=MarketSessionStatus.CLOSED,
        candles=body.candles,
        is_simulated=body.is_simulated,
        volume_is_proxy=body.volume_is_proxy,
        volume_source_note=body.volume_source_note,
        params=body.params,
    )


@router.get("/settings/chart", response_model=ChartPreferences)
async def get_chart_preferences(db: Session = Depends(get_db)) -> ChartPreferences:
    """Load persisted chart overlay toggles, colors, and indicator parameters."""
    row = db.get(UserSetting, CHART_PREFS_KEY)
    if not row or not row.value_json:
        return ChartPreferences()
    try:
        return ChartPreferences(**row.value_json)
    except Exception:
        return ChartPreferences()


@router.put("/settings/chart", response_model=ChartPreferences)
async def save_chart_preferences(
    body: ChartPreferences,
    db: Session = Depends(get_db),
) -> ChartPreferences:
    """Persist chart overlay toggles, colors, and indicator parameters."""
    row = db.get(UserSetting, CHART_PREFS_KEY)
    if row is None:
        row = UserSetting(key=CHART_PREFS_KEY, value_json=body.model_dump(mode="json"))
        db.add(row)
    else:
        row.value_json = body.model_dump(mode="json")
    db.commit()
    return body
