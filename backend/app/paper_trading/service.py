"""Paper Trading execution simulator and Trade Journal analytics (Section 18)."""

from datetime import datetime, timezone
from typing import List, Literal, Optional

from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.models import PaperTradeModel
from app.risk.calculator import (
    calculate_roundtrip_charges,
    load_charge_schedule,
    load_risk_limits,
)


class PaperOrderRequest(BaseModel):
    symbol: str = Field(min_length=1, max_length=40)
    exchange: Literal["NSE", "BSE"] = "NSE"
    side: Literal["BUY", "SELL"] = "BUY"
    quantity: int = Field(gt=0)
    entry_price: float = Field(gt=0.0)
    stop_loss: float = Field(gt=0.0)
    target: float = Field(gt=0.0)
    slippage_bps: Optional[float] = Field(default=None, ge=0.0, le=100.0)
    strategy: str = Field(default="SMC + Liquidity", max_length=80)
    trade_reason: str = ""
    screenshot_ref: str = ""
    notes: str = ""


class PaperCloseRequest(BaseModel):
    exit_price: float = Field(gt=0.0)
    notes: Optional[str] = None
    screenshot_ref: Optional[str] = None


class PaperJournalUpdateRequest(BaseModel):
    strategy: Optional[str] = Field(default=None, max_length=80)
    trade_reason: Optional[str] = None
    screenshot_ref: Optional[str] = None
    notes: Optional[str] = None


class PaperTradeOut(BaseModel):
    id: int
    symbol: str
    exchange: str
    side: str
    quantity: int
    requested_entry_price: float
    entry_price: float
    exit_price: Optional[float] = None
    stop_loss: float
    target: float
    slippage_bps: float
    status: str
    gross_pnl: float
    charges: float
    net_pnl: float
    strategy: str
    trade_reason: str
    screenshot_ref: str
    notes: str
    opened_at: datetime
    closed_at: Optional[datetime] = None


class StrategyStats(BaseModel):
    strategy: str
    trades: int
    win_rate: float
    net_pnl: float


class PaperPerformanceStats(BaseModel):
    total_trades: int
    open_trades: int
    winning_trades: int
    losing_trades: int
    win_rate: float
    gross_pnl: float
    total_charges: float
    net_pnl: float
    average_win: float
    average_loss: float
    profit_factor: Optional[float] = None
    max_drawdown: float
    strategy_performance: List[StrategyStats] = Field(default_factory=list)
    live_order_execution_enabled: bool = False


def _to_out(row: PaperTradeModel) -> PaperTradeOut:
    return PaperTradeOut(
        id=row.id,
        symbol=row.symbol,
        exchange=row.exchange,
        side=row.side,
        quantity=row.quantity,
        requested_entry_price=row.requested_entry_price,
        entry_price=row.entry_price,
        exit_price=row.exit_price,
        stop_loss=row.stop_loss,
        target=row.target,
        slippage_bps=row.slippage_bps,
        status=row.status,
        gross_pnl=row.gross_pnl,
        charges=row.charges,
        net_pnl=row.net_pnl,
        strategy=row.strategy,
        trade_reason=row.trade_reason,
        screenshot_ref=row.screenshot_ref,
        notes=row.notes,
        opened_at=row.opened_at,
        closed_at=row.closed_at,
    )


def place_paper_order(db: Session, req: PaperOrderRequest) -> PaperTradeOut:
    """Place a simulated paper trade enforcing daily risk limits and realistic entry slippage."""
    if req.side == "BUY" and not (req.stop_loss < req.entry_price < req.target):
        raise ValueError("For BUY paper order, stop_loss < entry_price < target is required.")
    if req.side == "SELL" and not (req.target < req.entry_price < req.stop_loss):
        raise ValueError("For SELL paper order, target < entry_price < stop_loss is required.")

    limits = load_risk_limits(db)
    open_count = db.query(PaperTradeModel).filter(PaperTradeModel.status == "OPEN").count()
    if open_count >= limits.max_open_positions:
        raise ValueError(f"Max open paper positions limit ({limits.max_open_positions}) reached.")

    # Enforce daily loss limit against today's closed net P&L
    today_utc = datetime.now(timezone.utc).date()
    closed_rows = db.query(PaperTradeModel).filter(PaperTradeModel.status == "CLOSED").all()
    today_pnl = sum(
        r.net_pnl
        for r in closed_rows
        if r.closed_at and r.closed_at.date() == today_utc
    )
    max_daily_loss = limits.default_capital * (limits.max_daily_loss_pct / 100.0)
    if today_pnl <= -max_daily_loss:
        raise ValueError(
            f"Daily loss limit breached (today net P&L ₹{today_pnl:,.2f} <= -₹{max_daily_loss:,.2f})."
        )

    slip_bps = req.slippage_bps if req.slippage_bps is not None else limits.default_slippage_bps
    slip_mult = slip_bps / 10000.0
    exec_entry = (
        round(req.entry_price * (1.0 + slip_mult), 2)
        if req.side == "BUY"
        else round(req.entry_price * (1.0 - slip_mult), 2)
    )

    row = PaperTradeModel(
        symbol=req.symbol.strip().upper(),
        exchange=req.exchange,
        side=req.side,
        quantity=req.quantity,
        requested_entry_price=req.entry_price,
        entry_price=exec_entry,
        stop_loss=req.stop_loss,
        target=req.target,
        slippage_bps=slip_bps,
        status="OPEN",
        strategy=req.strategy.strip() or "SMC + Liquidity",
        trade_reason=req.trade_reason,
        screenshot_ref=req.screenshot_ref,
        notes=req.notes,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return _to_out(row)


def close_paper_order(db: Session, trade_id: int, req: PaperCloseRequest) -> Optional[PaperTradeOut]:
    """Close an open paper position applying adverse exit slippage and NSE/BSE charges."""
    row = db.get(PaperTradeModel, trade_id)
    if not row:
        return None
    if row.status == "CLOSED":
        raise ValueError("Paper trade is already closed.")

    slip_mult = row.slippage_bps / 10000.0
    if row.side == "BUY":
        exec_exit = round(req.exit_price * (1.0 - slip_mult), 2)
        gross = round((exec_exit - row.entry_price) * row.quantity, 2)
        buy_p, sell_p = row.entry_price, exec_exit
    else:
        exec_exit = round(req.exit_price * (1.0 + slip_mult), 2)
        gross = round((row.entry_price - exec_exit) * row.quantity, 2)
        buy_p, sell_p = exec_exit, row.entry_price

    schedule = load_charge_schedule(db)
    ex = "BSE" if row.exchange == "BSE" else "NSE"
    charges = calculate_roundtrip_charges(buy_p, sell_p, row.quantity, ex, schedule)
    net = round(gross - charges.total_charges, 2)

    row.exit_price = exec_exit
    row.gross_pnl = gross
    row.charges = charges.total_charges
    row.net_pnl = net
    row.status = "CLOSED"
    row.closed_at = datetime.now(timezone.utc)
    if req.notes is not None:
        row.notes = req.notes
    if req.screenshot_ref is not None:
        row.screenshot_ref = req.screenshot_ref

    db.commit()
    db.refresh(row)
    return _to_out(row)


def update_journal_entry(db: Session, trade_id: int, req: PaperJournalUpdateRequest) -> Optional[PaperTradeOut]:
    row = db.get(PaperTradeModel, trade_id)
    if not row:
        return None
    if req.strategy is not None:
        row.strategy = req.strategy
    if req.trade_reason is not None:
        row.trade_reason = req.trade_reason
    if req.screenshot_ref is not None:
        row.screenshot_ref = req.screenshot_ref
    if req.notes is not None:
        row.notes = req.notes
    db.commit()
    db.refresh(row)
    return _to_out(row)


def compute_paper_performance(db: Session) -> PaperPerformanceStats:
    """Compute win rate, profit factor, max drawdown, and per-strategy stats."""
    settings = get_settings()
    all_rows = db.query(PaperTradeModel).order_by(PaperTradeModel.id.asc()).all()
    open_trades = sum(1 for r in all_rows if r.status == "OPEN")
    closed = [r for r in all_rows if r.status == "CLOSED"]

    if not closed:
        return PaperPerformanceStats(
            total_trades=0,
            open_trades=open_trades,
            winning_trades=0,
            losing_trades=0,
            win_rate=0.0,
            gross_pnl=0.0,
            total_charges=0.0,
            net_pnl=0.0,
            average_win=0.0,
            average_loss=0.0,
            profit_factor=None,
            max_drawdown=0.0,
            strategy_performance=[],
            live_order_execution_enabled=settings.LIVE_ORDER_EXECUTION_ENABLED,
        )

    wins = [r.net_pnl for r in closed if r.net_pnl > 0]
    losses = [r.net_pnl for r in closed if r.net_pnl < 0]
    gross_total = round(sum(r.gross_pnl for r in closed), 2)
    charges_total = round(sum(r.charges for r in closed), 2)
    net_total = round(sum(r.net_pnl for r in closed), 2)
    win_rate = round((len(wins) / len(closed)) * 100.0, 2)
    avg_win = round(sum(wins) / len(wins), 2) if wins else 0.0
    avg_loss = round(abs(sum(losses)) / len(losses), 2) if losses else 0.0
    sum_losses_abs = abs(sum(losses))
    profit_factor = round(sum(wins) / sum_losses_abs, 2) if sum_losses_abs > 0 else None

    # Max drawdown across closed-trade equity curve
    equity = 0.0
    peak = 0.0
    max_dd = 0.0
    for r in closed:
        equity += r.net_pnl
        if equity > peak:
            peak = equity
        dd = peak - equity
        if dd > max_dd:
            max_dd = dd

    # Strategy breakdown
    by_strat: dict[str, List[PaperTradeModel]] = {}
    for r in closed:
        by_strat.setdefault(r.strategy, []).append(r)

    strat_stats: List[StrategyStats] = []
    for strat, items in sorted(by_strat.items()):
        swins = sum(1 for x in items if x.net_pnl > 0)
        strat_stats.append(
            StrategyStats(
                strategy=strat,
                trades=len(items),
                win_rate=round((swins / len(items)) * 100.0, 2),
                net_pnl=round(sum(x.net_pnl for x in items), 2),
            )
        )

    return PaperPerformanceStats(
        total_trades=len(closed),
        open_trades=open_trades,
        winning_trades=len(wins),
        losing_trades=len(losses),
        win_rate=win_rate,
        gross_pnl=gross_total,
        total_charges=charges_total,
        net_pnl=net_total,
        average_win=avg_win,
        average_loss=avg_loss,
        profit_factor=profit_factor,
        max_drawdown=round(max_dd, 2),
        strategy_performance=strat_stats,
        live_order_execution_enabled=settings.LIVE_ORDER_EXECUTION_ENABLED,
    )
