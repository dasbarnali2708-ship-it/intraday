"""Health and centralized Data Source Management endpoints."""

from typing import List

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel

from app.core.config import get_settings
from app.market_data.schemas import DataSourceHealth

router = APIRouter(prefix="/api", tags=["health-and-sources"])


class AdapterToggleRequest(BaseModel):
    enabled: bool


@router.get("/health")
async def health_check(request: Request) -> dict:
    settings = get_settings()
    registry = getattr(request.app.state, "registry", None)
    return {
        "status": "ok",
        "app": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "environment": settings.APP_ENV,
        "live_order_execution_enabled": settings.LIVE_ORDER_EXECUTION_ENABLED,
        "allow_demo_data": settings.ALLOW_DEMO_DATA,
        "enable_public_market_feed": settings.ENABLE_PUBLIC_MARKET_FEED,
        "demo_mode_active": bool(registry.demo_mode_active) if registry else settings.ALLOW_DEMO_DATA,
    }


@router.post("/sources/demo-mode")
async def set_demo_mode(body: AdapterToggleRequest, request: Request) -> dict:
    """Explicitly toggle DEMO DATA replay fallback for unconfigured feeds (always labeled DEMO DATA)."""
    registry = request.app.state.registry
    registry.demo_mode_active = body.enabled
    registry.bump_version()
    return {"demo_mode_active": registry.demo_mode_active}


@router.get("/sources", response_model=List[DataSourceHealth])
async def list_data_sources(request: Request) -> List[DataSourceHealth]:
    """Return status, API health, delay, error state, and missing requirements for all adapters."""
    registry = request.app.state.registry
    return registry.get_all_health()


@router.patch("/sources/{adapter_id}", response_model=DataSourceHealth)
async def toggle_data_source(adapter_id: str, body: AdapterToggleRequest, request: Request) -> DataSourceHealth:
    """Enable or disable a specific market data adapter."""
    registry = request.app.state.registry
    updated = registry.set_adapter_enabled(adapter_id, body.enabled)
    if updated is None:
        raise HTTPException(status_code=404, detail=f"Data source adapter '{adapter_id}' not found.")
    return updated
