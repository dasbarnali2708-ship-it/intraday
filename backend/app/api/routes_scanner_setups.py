"""REST endpoints for Stock Scanner (Section 13) and Intraday Trade Setup Engine (Section 14)."""

from typing import Dict, List, Optional

from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.analysis.chart_service import analyze_candle_series, fetch_and_analyze_chart
from app.db.base import get_db
from app.market_data.schemas import DataStatus, MarketSessionStatus, NormalizedCandle, Timeframe
from app.market_direction.engine import evaluate_market_direction, load_direction_config
from app.scanner.engine import ScannerFilterCriteria, ScannerResponse, run_stock_scanner
from app.setups.engine import SetupRuleConfig, TradeSetup, generate_trade_setup

router = APIRouter(prefix="/api", tags=["scanner-and-setups"])


class CustomScanRequest(BaseModel):
    filters: ScannerFilterCriteria = Field(default_factory=ScannerFilterCriteria)
    custom_series: Optional[Dict[str, List[NormalizedCandle]]] = None


class SetupEvaluateRequest(BaseModel):
    symbol: str = "NIFTY 50"
    exchange: str = "NSE"
    timeframe: Timeframe = Timeframe.M5
    rules: SetupRuleConfig = Field(default_factory=SetupRuleConfig)
    candles: Optional[List[NormalizedCandle]] = None
    is_simulated: bool = True


@router.post("/scanner/scan", response_model=ScannerResponse)
async def scan_stocks(body: CustomScanRequest, request: Request) -> ScannerResponse:
    """Scan NSE/BSE stocks using the shared chart analysis engine."""
    return await run_stock_scanner(
        request.app.state.registry,
        filters=body.filters,
        custom_series=body.custom_series,
    )


@router.get("/setups/{symbol}", response_model=TradeSetup)
async def get_trade_setup(
    symbol: str,
    request: Request,
    timeframe: Timeframe = Query(default=Timeframe.M5),
    min_confirmations: int = Query(default=4, ge=2, le=7),
    min_risk_reward: float = Query(default=1.5, ge=1.0, le=5.0),
    db: Session = Depends(get_db),
) -> TradeSetup:
    """Evaluate a symbol using shared analysis + market bias and return BUY/SELL/NO_TRADE."""
    registry = request.app.state.registry
    analysis = await fetch_and_analyze_chart(registry, symbol=symbol, timeframe=timeframe, limit=250)
    dir_report = await evaluate_market_direction(registry, load_direction_config(db))
    rules = SetupRuleConfig(min_confirmations=min_confirmations, min_risk_reward=min_risk_reward)
    return generate_trade_setup(analysis, market_direction=dir_report, rules=rules)


@router.post("/setups/evaluate", response_model=TradeSetup)
async def evaluate_trade_setup(
    body: SetupEvaluateRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> TradeSetup:
    """Evaluate trade setup from live feed or caller-supplied historical candles."""
    registry = request.app.state.registry
    if body.candles is not None:
        analysis = analyze_candle_series(
            symbol=body.symbol.upper(),
            exchange=body.exchange.upper(),
            timeframe=body.timeframe,
            provider="Imported Historical Dataset",
            status=DataStatus.DEMO_DATA if body.is_simulated else DataStatus.DELAYED_DATA,
            session_status=MarketSessionStatus.CLOSED,
            candles=body.candles,
            is_simulated=body.is_simulated,
        )
    else:
        analysis = await fetch_and_analyze_chart(registry, symbol=body.symbol, timeframe=body.timeframe, limit=250)

    dir_report = await evaluate_market_direction(registry, load_direction_config(db))
    return generate_trade_setup(analysis, market_direction=dir_report, rules=body.rules)
