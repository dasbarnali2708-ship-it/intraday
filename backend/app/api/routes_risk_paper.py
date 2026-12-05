"""REST endpoints for Risk Management (Section 16), Paper Trading, and Trade Journal (Section 18)."""

from typing import List

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.db.base import get_db
from app.db.models import PaperTradeModel
from app.paper_trading.service import (
    PaperCloseRequest,
    PaperJournalUpdateRequest,
    PaperOrderRequest,
    PaperPerformanceStats,
    PaperTradeOut,
    _to_out,
    close_paper_order,
    compute_paper_performance,
    place_paper_order,
    update_journal_entry,
)
from app.risk.calculator import (
    ChargeSchedule,
    RiskCalculationRequest,
    RiskCalculationResult,
    RiskLimitsConfig,
    calculate_risk_and_position,
    load_charge_schedule,
    load_risk_limits,
    save_charge_schedule,
    save_risk_limits,
)

router = APIRouter(prefix="/api", tags=["risk-and-paper-trading"])


@router.get("/risk/charges", response_model=ChargeSchedule)
async def get_charge_schedule(db: Session = Depends(get_db)) -> ChargeSchedule:
    return load_charge_schedule(db)


@router.put("/risk/charges", response_model=ChargeSchedule)
async def update_charge_schedule(body: ChargeSchedule, db: Session = Depends(get_db)) -> ChargeSchedule:
    return save_charge_schedule(db, body)


@router.get("/risk/limits", response_model=RiskLimitsConfig)
async def get_risk_limits(db: Session = Depends(get_db)) -> RiskLimitsConfig:
    return load_risk_limits(db)


@router.put("/risk/limits", response_model=RiskLimitsConfig)
async def update_risk_limits(body: RiskLimitsConfig, db: Session = Depends(get_db)) -> RiskLimitsConfig:
    return save_risk_limits(db, body)


@router.post("/risk/calculate", response_model=RiskCalculationResult)
async def calculate_risk(body: RiskCalculationRequest, db: Session = Depends(get_db)) -> RiskCalculationResult:
    schedule = load_charge_schedule(db)
    limits = load_risk_limits(db)
    try:
        return calculate_risk_and_position(body, schedule, limits)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.get("/paper/trades", response_model=List[PaperTradeOut])
async def list_paper_trades(db: Session = Depends(get_db)) -> List[PaperTradeOut]:
    rows = db.query(PaperTradeModel).order_by(PaperTradeModel.id.desc()).all()
    return [_to_out(r) for r in rows]


@router.post("/paper/orders", response_model=PaperTradeOut)
async def create_paper_order(body: PaperOrderRequest, db: Session = Depends(get_db)) -> PaperTradeOut:
    try:
        return place_paper_order(db, body)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/paper/orders/{trade_id}/close", response_model=PaperTradeOut)
async def close_paper_trade(
    trade_id: int,
    body: PaperCloseRequest,
    db: Session = Depends(get_db),
) -> PaperTradeOut:
    try:
        closed = close_paper_order(db, trade_id, body)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    if closed is None:
        raise HTTPException(status_code=404, detail="Paper trade not found.")
    return closed


@router.patch("/paper/trades/{trade_id}", response_model=PaperTradeOut)
async def patch_journal_entry(
    trade_id: int,
    body: PaperJournalUpdateRequest,
    db: Session = Depends(get_db),
) -> PaperTradeOut:
    updated = update_journal_entry(db, trade_id, body)
    if updated is None:
        raise HTTPException(status_code=404, detail="Paper trade not found.")
    return updated


@router.get("/paper/stats", response_model=PaperPerformanceStats)
async def get_paper_stats(db: Session = Depends(get_db)) -> PaperPerformanceStats:
    return compute_paper_performance(db)
