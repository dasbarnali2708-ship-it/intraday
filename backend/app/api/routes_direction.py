"""REST endpoints for the Market Direction Confirmation Engine and Pre-Market Briefing."""

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.db.base import get_db
from app.market_direction.engine import (
    build_pre_market_briefing,
    default_direction_config,
    evaluate_market_direction,
    load_direction_config,
    save_direction_config,
)
from app.market_direction.schemas import (
    DirectionConfigUpdateRequest,
    DirectionEngineConfig,
    MarketDirectionReport,
    PreMarketBriefing,
)

router = APIRouter(prefix="/api/direction", tags=["market-direction"])


@router.get("/config", response_model=DirectionEngineConfig)
async def get_direction_config(db: Session = Depends(get_db)) -> DirectionEngineConfig:
    """Return persisted Market Direction factor weights and ON/OFF settings."""
    return load_direction_config(db)


@router.put("/config", response_model=DirectionEngineConfig)
async def update_direction_config(
    body: DirectionConfigUpdateRequest,
    db: Session = Depends(get_db),
) -> DirectionEngineConfig:
    """Update and persist Market Direction factor weights and ON/OFF switches."""
    current = load_direction_config(db)
    updated = DirectionEngineConfig(
        factors=body.factors,
        min_active_weight_pct=(
            body.min_active_weight_pct
            if body.min_active_weight_pct is not None
            else current.min_active_weight_pct
        ),
    )
    return save_direction_config(db, updated)


@router.post("/config/reset", response_model=DirectionEngineConfig)
async def reset_direction_config(db: Session = Depends(get_db)) -> DirectionEngineConfig:
    """Restore default Market Direction factor weights and ON/OFF settings."""
    return save_direction_config(db, default_direction_config())


@router.get("/evaluate", response_model=MarketDirectionReport)
async def get_market_direction_evaluation(
    request: Request,
    db: Session = Depends(get_db),
) -> MarketDirectionReport:
    """Evaluate all 9 weighted market confirmation factors and return transparent 0-100 bias."""
    config = load_direction_config(db)
    return await evaluate_market_direction(request.app.state.registry, config)


@router.get("/pre-market", response_model=PreMarketBriefing)
async def get_pre_market_briefing(request: Request) -> PreMarketBriefing:
    """Return pre-market opening briefing separate from confirmed intraday direction."""
    return await build_pre_market_briefing(request.app.state.registry)
