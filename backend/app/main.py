"""FastAPI entrypoint for the Indian Intraday Trading Intelligence Platform."""

import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware

from app.api.routes_analysis import router as analysis_router
from app.api.routes_backtest import router as backtest_router
from app.api.routes_direction import router as direction_router
from app.api.routes_health import router as health_router
from app.api.routes_market import router as market_router
from app.api.routes_risk_paper import router as risk_paper_router
from app.api.routes_scanner_setups import router as scanner_setups_router
from app.api.routes_watchlist import router as watchlist_router
from app.core.config import get_settings
from app.core.exceptions import register_exception_handlers
from app.core.logging import logger
from app.db.base import init_db
from app.market_data.overview import build_dashboard_snapshot
from app.market_data.registry import DataSourceRegistry
from app.market_data.schemas import Timeframe


async def _prewarm_market_cache(registry: DataSourceRegistry) -> None:
    """Pre-populate public feed cache on production startup without blocking requests."""
    try:
        await asyncio.gather(
            build_dashboard_snapshot(registry),
            registry.get_candles("NIFTY 50", Timeframe.M5, limit=120),
        )
        logger.info("Background market cache pre-warm completed.")
    except Exception as exc:
        logger.debug("Background market cache pre-warm skipped/partial: %s", exc)


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    init_db()
    app.state.registry = DataSourceRegistry(settings)
    prewarm_task = None
    if settings.APP_ENV == "production" and settings.ENABLE_PUBLIC_MARKET_FEED:
        prewarm_task = asyncio.create_task(_prewarm_market_cache(app.state.registry))
    logger.info("Initialized %s v%s", settings.APP_NAME, settings.APP_VERSION)
    yield
    if prewarm_task and not prewarm_task.done():
        prewarm_task.cancel()
    logger.info("Shutting down %s", settings.APP_NAME)


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title=settings.APP_NAME,
        version=settings.APP_VERSION,
        lifespan=lifespan,
    )
    app.add_middleware(GZipMiddleware, minimum_size=1000)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_origin_regex=settings.CORS_ORIGIN_REGEX or None,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    register_exception_handlers(app)
    app.include_router(health_router)
    app.include_router(market_router)
    app.include_router(direction_router)
    app.include_router(analysis_router)
    app.include_router(scanner_setups_router)
    app.include_router(watchlist_router)
    app.include_router(risk_paper_router)
    app.include_router(backtest_router)

    @app.get("/", tags=["health-and-sources"])
    async def read_root() -> dict:
        return {
            "status": "ok",
            "app": settings.APP_NAME,
            "version": settings.APP_VERSION,
            "health": "/api/health",
            "docs": "/docs",
        }

    return app


app = create_app()
