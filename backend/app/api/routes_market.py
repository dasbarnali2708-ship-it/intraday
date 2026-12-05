"""Normalized market quotes, candles, breadth, sessions, and WebSocket stream routes."""

import asyncio
from datetime import datetime, timezone
from typing import List, Optional

from fastapi import APIRouter, Query, Request, WebSocket, WebSocketDisconnect

from app.market_data.adapters.gift_nifty import GiftNiftyAnalysis, evaluate_gift_nifty_opening
from app.market_data.adapters.india_vix import IndiaVixAnalysis, classify_india_vix_trend
from app.market_data.instruments import INSTRUMENT_CATALOG
from app.market_data.overview import (
    BseOverview,
    DashboardSnapshot,
    GlobalMarketsOverview,
    NseOverview,
    build_bse_overview,
    build_dashboard_snapshot,
    build_global_overview,
    build_nse_overview,
)
from app.market_data.schemas import (
    InstrumentMetadata,
    MarketBreadthData,
    MarketSessionStatus,
    NormalizedCandleSeries,
    NormalizedQuote,
    Timeframe,
)
from app.market_data.sessions import get_exchange_session_status

router = APIRouter(prefix="/api/market", tags=["market-data"])


@router.get("/instruments", response_model=List[InstrumentMetadata])
async def list_instruments() -> List[InstrumentMetadata]:
    """Return the canonical catalog of monitored NSE, BSE, GIFT NIFTY, and Global instruments."""
    return INSTRUMENT_CATALOG


@router.get("/sessions")
async def list_exchange_sessions() -> dict:
    """Return current session state across NSE, BSE, NSEIX (GIFT NIFTY), and major global exchanges."""
    now = datetime.now(timezone.utc)
    exchanges = ["NSE", "BSE", "NSEIX", "NYSE", "NASDAQ", "CBOE", "TSE", "HKEX", "SSE", "KRX", "XETRA", "LSE", "EURONEXT"]
    return {
        "timestamp_utc": now.isoformat(),
        "sessions": {ex: get_exchange_session_status(ex, now_utc=now).value for ex in exchanges},
    }


@router.get("/quotes", response_model=List[NormalizedQuote])
async def get_quotes(
    request: Request,
    symbols: Optional[str] = Query(default=None, description="Comma-separated canonical symbols"),
) -> List[NormalizedQuote]:
    """Fetch normalized quotes via centralized DataSourceRegistry."""
    registry = request.app.state.registry
    symbol_list = [s.strip() for s in symbols.split(",") if s.strip()] if symbols else None
    return await registry.get_quotes(symbol_list)


@router.get("/quote/{symbol}", response_model=NormalizedQuote)
async def get_single_quote(symbol: str, request: Request) -> NormalizedQuote:
    """Fetch a single normalized quote."""
    registry = request.app.state.registry
    return await registry.get_quote(symbol)


@router.get("/candles/{symbol}", response_model=NormalizedCandleSeries)
async def get_candles(
    symbol: str,
    request: Request,
    timeframe: Timeframe = Query(default=Timeframe.M5),
    limit: int = Query(default=200, ge=10, le=1000),
) -> NormalizedCandleSeries:
    """Fetch validated, deduplicated OHLCV candles for a symbol and timeframe."""
    registry = request.app.state.registry
    return await registry.get_candles(symbol, timeframe=timeframe, limit=limit)


@router.get("/breadth/{exchange}", response_model=MarketBreadthData)
async def get_market_breadth(exchange: str, request: Request) -> MarketBreadthData:
    """Fetch NSE or BSE market breadth statistics."""
    registry = request.app.state.registry
    return await registry.get_breadth(exchange)


@router.get("/gift-nifty", response_model=GiftNiftyAnalysis)
async def get_gift_nifty_status(request: Request) -> GiftNiftyAnalysis:
    """Fetch GIFT NIFTY and evaluate non-guaranteed opening gap indication vs NIFTY 50 close."""
    registry = request.app.state.registry
    gift_quote = await registry.get_quote("GIFT NIFTY")
    nifty_quote = await registry.get_quote("NIFTY 50")
    return evaluate_gift_nifty_opening(gift_quote, nifty_quote.previous_close)


@router.get("/india-vix", response_model=IndiaVixAnalysis)
async def get_india_vix_status(request: Request) -> IndiaVixAnalysis:
    """Fetch India VIX and classify volatility regime."""
    registry = request.app.state.registry
    vix_quote = await registry.get_quote("INDIA VIX")
    return classify_india_vix_trend(vix_quote)


@router.get("/global", response_model=GlobalMarketsOverview)
async def get_global_markets_overview(request: Request) -> GlobalMarketsOverview:
    """Return US, Asian, and European markets with overall sentiment."""
    return await build_global_overview(request.app.state.registry)


@router.get("/nse", response_model=NseOverview)
async def get_nse_overview(request: Request) -> NseOverview:
    """Return NSE indices, India VIX, breadth, and movers."""
    return await build_nse_overview(request.app.state.registry)


@router.get("/bse", response_model=BseOverview)
async def get_bse_overview(request: Request) -> BseOverview:
    """Return BSE SENSEX, BANKEX, breadth, and movers."""
    return await build_bse_overview(request.app.state.registry)


@router.get("/dashboard", response_model=DashboardSnapshot)
async def get_dashboard_snapshot(request: Request) -> DashboardSnapshot:
    """Return unified institutional dashboard snapshot."""
    return await build_dashboard_snapshot(request.app.state.registry)


@router.websocket("/ws/quotes")
async def websocket_quotes(websocket: WebSocket) -> None:
    """Stream normalized quotes + adapter health snapshots to connected terminals."""
    await websocket.accept()
    registry = websocket.app.state.registry
    symbols_param = websocket.query_params.get("symbols")
    symbol_list = [s.strip() for s in symbols_param.split(",") if s.strip()] if symbols_param else [
        "NIFTY 50",
        "BANK NIFTY",
        "SENSEX",
        "INDIA VIX",
        "GIFT NIFTY",
    ]
    try:
        while True:
            quotes = await registry.get_quotes(symbol_list)
            sources = registry.get_all_health()
            await websocket.send_json(
                {
                    "type": "market_snapshot",
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                    "quotes": [q.model_dump(mode="json") for q in quotes],
                    "sources": [s.model_dump(mode="json") for s in sources],
                }
            )
            nse_session = get_exchange_session_status("NSE")
            await asyncio.sleep(60.0 if nse_session == MarketSessionStatus.CLOSED else 15.0)
    except WebSocketDisconnect:
        return
