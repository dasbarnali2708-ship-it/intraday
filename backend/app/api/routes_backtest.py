"""REST endpoint for Historical Strategy Backtesting (Section 19)."""

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from app.backtesting.engine import BacktestRequest, BacktestResponse, run_backtest
from app.db.base import get_db
from app.risk.calculator import load_charge_schedule

router = APIRouter(prefix="/api/backtest", tags=["backtesting"])


@router.post("/run", response_model=BacktestResponse)
async def execute_backtest(
    body: BacktestRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> BacktestResponse:
    """Run causal bar-by-bar backtest on live/historical candles or caller-supplied series."""
    candles = body.candles
    if candles is None:
        series = await request.app.state.registry.get_candles(body.symbol, timeframe=body.timeframe, limit=1000)
        if not series.candles:
            raise HTTPException(
                status_code=422,
                detail=series.missing_reason
                or f"No historical candles available for {body.symbol}. Supply OHLCV candles or configure a data feed.",
            )
        candles = series.candles

    schedule = load_charge_schedule(db)
    try:
        return run_backtest(candles, body, charge_schedule=schedule)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
