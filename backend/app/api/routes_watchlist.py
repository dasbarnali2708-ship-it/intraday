"""REST endpoints for Multi-Watchlist Management and Deduplicated Alerts (Section 17)."""

from datetime import datetime, timezone
from typing import Dict, List, Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.analysis.chart_service import analyze_candle_series, fetch_and_analyze_chart
from app.db.base import get_db
from app.db.models import AlertRuleModel, WatchlistModel
from app.market_data.schemas import DataStatus, MarketSessionStatus, NormalizedCandle, Timeframe

router = APIRouter(prefix="/api/watchlists", tags=["watchlists-and-alerts"])

AlertConditionType = Literal[
    "PRICE_ABOVE",
    "PRICE_BELOW",
    "EMA_CROSS_BULLISH",
    "EMA_CROSS_BEARISH",
    "RSI_OVERBOUGHT",
    "RSI_OVERSOLD",
    "VOLUME_SPIKE",
    "BOS",
    "CHOCH",
    "BSL_SWEEP",
    "SSL_SWEEP",
    "FVG_REACTION",
    "OB_REACTION",
    "SR_BREAKOUT",
]


class WatchlistOut(BaseModel):
    id: int
    name: str
    symbols: List[str]


class WatchlistCreate(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    symbols: List[str] = Field(default_factory=list)


class WatchlistUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=80)
    symbols: Optional[List[str]] = None


class AlertRuleOut(BaseModel):
    id: int
    watchlist_id: int
    symbol: str
    timeframe: Timeframe
    condition_type: AlertConditionType
    threshold_value: Optional[float] = None
    enabled: bool
    last_triggered_event_key: str = ""


class AlertRuleCreate(BaseModel):
    watchlist_id: int
    symbol: str
    timeframe: Timeframe = Timeframe.M5
    condition_type: AlertConditionType
    threshold_value: Optional[float] = None


class TriggeredAlert(BaseModel):
    rule_id: int
    symbol: str
    timeframe: str
    condition_type: str
    event_key: str
    message: str
    timestamp: datetime


class EvaluateAlertsRequest(BaseModel):
    custom_series: Optional[Dict[str, List[NormalizedCandle]]] = None


def _ensure_default_watchlist(db: Session) -> None:
    if db.query(WatchlistModel).count() == 0:
        default_wl = WatchlistModel(
            name="Core Intraday Watchlist",
            symbols_json=["NIFTY 50", "BANK NIFTY", "RELIANCE", "HDFCBANK", "ICICIBANK"],
        )
        db.add(default_wl)
        db.commit()


@router.get("", response_model=List[WatchlistOut])
async def list_watchlists(db: Session = Depends(get_db)) -> List[WatchlistOut]:
    _ensure_default_watchlist(db)
    rows = db.query(WatchlistModel).order_by(WatchlistModel.id.asc()).all()
    return [WatchlistOut(id=r.id, name=r.name, symbols=list(r.symbols_json or [])) for r in rows]


@router.post("", response_model=WatchlistOut)
async def create_watchlist(body: WatchlistCreate, db: Session = Depends(get_db)) -> WatchlistOut:
    existing = db.query(WatchlistModel).filter(WatchlistModel.name == body.name.strip()).first()
    if existing:
        raise HTTPException(status_code=409, detail=f"Watchlist '{body.name}' already exists.")
    wl = WatchlistModel(
        name=body.name.strip(),
        symbols_json=sorted({s.strip().upper() for s in body.symbols if s.strip()}),
    )
    db.add(wl)
    db.commit()
    db.refresh(wl)
    return WatchlistOut(id=wl.id, name=wl.name, symbols=list(wl.symbols_json))


@router.put("/{watchlist_id}", response_model=WatchlistOut)
async def update_watchlist(
    watchlist_id: int,
    body: WatchlistUpdate,
    db: Session = Depends(get_db),
) -> WatchlistOut:
    wl = db.get(WatchlistModel, watchlist_id)
    if not wl:
        raise HTTPException(status_code=404, detail="Watchlist not found.")
    if body.name is not None:
        wl.name = body.name.strip()
    if body.symbols is not None:
        wl.symbols_json = [s.strip().upper() for s in body.symbols if s.strip()]
    db.commit()
    db.refresh(wl)
    return WatchlistOut(id=wl.id, name=wl.name, symbols=list(wl.symbols_json))


@router.delete("/{watchlist_id}")
async def delete_watchlist(watchlist_id: int, db: Session = Depends(get_db)) -> dict:
    wl = db.get(WatchlistModel, watchlist_id)
    if not wl:
        raise HTTPException(status_code=404, detail="Watchlist not found.")
    db.query(AlertRuleModel).filter(AlertRuleModel.watchlist_id == watchlist_id).delete()
    db.delete(wl)
    db.commit()
    return {"deleted": watchlist_id}


@router.get("/alerts", response_model=List[AlertRuleOut])
async def list_alert_rules(db: Session = Depends(get_db)) -> List[AlertRuleOut]:
    rows = db.query(AlertRuleModel).order_by(AlertRuleModel.id.desc()).all()
    return [
        AlertRuleOut(
            id=r.id,
            watchlist_id=r.watchlist_id,
            symbol=r.symbol,
            timeframe=Timeframe(r.timeframe),
            condition_type=r.condition_type,  # type: ignore[arg-type]
            threshold_value=r.threshold_value,
            enabled=r.enabled,
            last_triggered_event_key=r.last_triggered_event_key,
        )
        for r in rows
    ]


@router.post("/alerts", response_model=AlertRuleOut)
async def create_alert_rule(body: AlertRuleCreate, db: Session = Depends(get_db)) -> AlertRuleOut:
    wl = db.get(WatchlistModel, body.watchlist_id)
    if not wl:
        raise HTTPException(status_code=404, detail="Watchlist not found.")
    row = AlertRuleModel(
        watchlist_id=body.watchlist_id,
        symbol=body.symbol.strip().upper(),
        timeframe=body.timeframe.value,
        condition_type=body.condition_type,
        threshold_value=body.threshold_value,
        enabled=True,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return AlertRuleOut(
        id=row.id,
        watchlist_id=row.watchlist_id,
        symbol=row.symbol,
        timeframe=Timeframe(row.timeframe),
        condition_type=row.condition_type,  # type: ignore[arg-type]
        threshold_value=row.threshold_value,
        enabled=row.enabled,
        last_triggered_event_key=row.last_triggered_event_key,
    )


@router.delete("/alerts/{rule_id}")
async def delete_alert_rule(rule_id: int, db: Session = Depends(get_db)) -> dict:
    row = db.get(AlertRuleModel, rule_id)
    if not row:
        raise HTTPException(status_code=404, detail="Alert rule not found.")
    db.delete(row)
    db.commit()
    return {"deleted": rule_id}


@router.post("/alerts/evaluate", response_model=List[TriggeredAlert])
async def evaluate_alerts(
    request: Request,
    body: Optional[EvaluateAlertsRequest] = None,
    db: Session = Depends(get_db),
) -> List[TriggeredAlert]:
    """Evaluate all enabled alert rules and emit deduplicated triggers for new confirmed events."""
    rules = db.query(AlertRuleModel).filter(AlertRuleModel.enabled.is_(True)).all()
    if not rules:
        return []

    registry = request.app.state.registry
    custom_map = (body.custom_series if body else None) or {}
    triggered: List[TriggeredAlert] = []
    cache: dict[tuple[str, str], object] = {}

    for rule in rules:
        key = (rule.symbol, rule.timeframe)
        if key not in cache:
            tf = Timeframe(rule.timeframe)
            if rule.symbol in custom_map:
                cache[key] = analyze_candle_series(
                    symbol=rule.symbol,
                    exchange="NSE",
                    timeframe=tf,
                    provider="Imported Historical Dataset",
                    status=DataStatus.DEMO_DATA,
                    session_status=MarketSessionStatus.CLOSED,
                    candles=custom_map[rule.symbol],
                    is_simulated=True,
                )
            else:
                cache[key] = await fetch_and_analyze_chart(registry, rule.symbol, timeframe=tf, limit=250)

        analysis = cache[key]
        if not getattr(analysis, "candles", None):
            continue

        bar = analysis.candles[-1]
        ind = analysis.indicators
        smc = analysis.smc
        liq = analysis.liquidity
        sr = analysis.support_resistance

        event_key = ""
        msg = ""
        ct = rule.condition_type

        if ct == "PRICE_ABOVE" and rule.threshold_value is not None and bar.close >= rule.threshold_value:
            event_key = f"PRICE_ABOVE:{rule.threshold_value}:{bar.timestamp}"
            msg = f"{rule.symbol} closed at {bar.close:.2f} >= {rule.threshold_value:.2f}"
        elif ct == "PRICE_BELOW" and rule.threshold_value is not None and bar.close <= rule.threshold_value:
            event_key = f"PRICE_BELOW:{rule.threshold_value}:{bar.timestamp}"
            msg = f"{rule.symbol} closed at {bar.close:.2f} <= {rule.threshold_value:.2f}"
        elif ct == "EMA_CROSS_BULLISH" and ind and ind.ema_summary.short_term_momentum == "BULLISH":
            event_key = f"EMA_BULL:{bar.timestamp}"
            msg = f"{rule.symbol} EMA 9 > EMA 15 bullish momentum"
        elif ct == "EMA_CROSS_BEARISH" and ind and ind.ema_summary.short_term_momentum == "BEARISH":
            event_key = f"EMA_BEAR:{bar.timestamp}"
            msg = f"{rule.symbol} EMA 9 < EMA 15 bearish momentum"
        elif ct == "RSI_OVERBOUGHT" and ind and ind.rsi_summary.zone == "OVERBOUGHT":
            event_key = f"RSI_OB:{bar.timestamp}"
            msg = f"{rule.symbol} RSI overbought ({ind.rsi_summary.current})"
        elif ct == "RSI_OVERSOLD" and ind and ind.rsi_summary.zone == "OVERSOLD":
            event_key = f"RSI_OS:{bar.timestamp}"
            msg = f"{rule.symbol} RSI oversold ({ind.rsi_summary.current})"
        elif ct == "VOLUME_SPIKE" and ind and ind.volume_summary.is_volume_spike:
            event_key = f"VOL_SPIKE:{bar.timestamp}"
            msg = f"{rule.symbol} Volume spike (RVOL {ind.volume_summary.relative_volume})"
        elif ct == "BOS" and smc and smc.bos_events:
            last_bos = smc.bos_events[-1]
            event_key = f"BOS:{last_bos.direction}:{last_bos.timestamp}"
            msg = f"{rule.symbol} {last_bos.direction} BOS @ {last_bos.broken_level:.2f}"
        elif ct == "CHOCH" and smc and any(c.status == "CONFIRMED" for c in smc.choch_events):
            last_ch = [c for c in smc.choch_events if c.status == "CONFIRMED"][-1]
            event_key = f"CHOCH:{last_ch.direction}:{last_ch.timestamp}"
            msg = f"{rule.symbol} CONFIRMED {last_ch.direction} CHoCH @ {last_ch.broken_level:.2f}"
        elif ct == "BSL_SWEEP" and liq and any(s.sweep_type == "BSL_SWEEP" and s.confirmation_status != "FAILED" for s in liq.sweeps):
            sw = [s for s in liq.sweeps if s.sweep_type == "BSL_SWEEP" and s.confirmation_status != "FAILED"][-1]
            event_key = f"BSL_SWEEP:{sw.liquidity_level}:{sw.sweep_candle_timestamp}"
            msg = f"{rule.symbol} {sw.confirmation_status} BSL SWEEP @ {sw.liquidity_level:.2f}"
        elif ct == "SSL_SWEEP" and liq and any(s.sweep_type == "SSL_SWEEP" and s.confirmation_status != "FAILED" for s in liq.sweeps):
            sw = [s for s in liq.sweeps if s.sweep_type == "SSL_SWEEP" and s.confirmation_status != "FAILED"][-1]
            event_key = f"SSL_SWEEP:{sw.liquidity_level}:{sw.sweep_candle_timestamp}"
            msg = f"{rule.symbol} {sw.confirmation_status} SSL SWEEP @ {sw.liquidity_level:.2f}"
        elif ct == "OB_REACTION" and smc and any(ob.status == "FRESH" and ob.low <= bar.high and ob.high >= bar.low for ob in smc.order_blocks):
            event_key = f"OB_REACT:{bar.timestamp}"
            msg = f"{rule.symbol} reacting inside fresh Order Block"
        elif ct == "FVG_REACTION" and smc and any(f.status != "FILLED" and f.bottom <= bar.high and f.top >= bar.low for f in smc.fvgs):
            event_key = f"FVG_REACT:{bar.timestamp}"
            msg = f"{rule.symbol} reacting inside unfilled FVG"
        elif ct == "SR_BREAKOUT" and sr and sr.nearest_resistance is not None and bar.close > sr.nearest_resistance:
            event_key = f"SR_BREAK:{sr.nearest_resistance}:{bar.timestamp}"
            msg = f"{rule.symbol} broke resistance {sr.nearest_resistance:.2f}"

        if event_key and event_key != rule.last_triggered_event_key:
            rule.last_triggered_event_key = event_key
            triggered.append(
                TriggeredAlert(
                    rule_id=rule.id,
                    symbol=rule.symbol,
                    timeframe=rule.timeframe,
                    condition_type=rule.condition_type,
                    event_key=event_key,
                    message=msg,
                    timestamp=datetime.now(timezone.utc),
                )
            )

    if triggered:
        db.commit()
    return triggered
