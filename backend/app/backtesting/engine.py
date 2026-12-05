"""Causal, non-look-ahead Historical Backtesting Engine (Section 19)."""

import math
from typing import Dict, List, Literal, Optional

from pydantic import BaseModel, Field

from app.analysis.indicators import compute_ema_series, compute_rsi_series
from app.analysis.liquidity import compute_liquidity_analysis
from app.analysis.smc import SmcConfig, compute_smc_analysis
from app.market_data.schemas import NormalizedCandle, Timeframe
from app.market_data.validation import validate_and_normalize_candles
from app.risk.calculator import ChargeSchedule, calculate_roundtrip_charges

BacktestStrategyId = Literal[
    "EMA_CROSSOVER",
    "RSI_REVERSAL",
    "VOLUME_BREAKOUT",
    "BOS_FOLLOW",
    "CHOCH_REVERSAL",
    "LIQUIDITY_SWEEP",
    "OB_REACTION",
    "FVG_REACTION",
    "SR_BREAKOUT",
]


class BacktestRequest(BaseModel):
    symbol: str = "NIFTY 50"
    exchange: Literal["NSE", "BSE"] = "NSE"
    timeframe: Timeframe = Timeframe.M5
    strategy: BacktestStrategyId = "EMA_CROSSOVER"
    use_ema_200_filter: bool = False
    initial_capital: float = Field(default=100000.0, gt=0.0)
    risk_percent_per_trade: float = Field(default=1.0, gt=0.0, le=10.0)
    stop_loss_pct: float = Field(default=0.005, gt=0.0005, le=0.1)
    risk_reward_ratio: float = Field(default=2.0, ge=1.0, le=10.0)
    slippage_bps: float = Field(default=2.0, ge=0.0, le=100.0)
    out_of_sample_split_pct: float = Field(default=0.3, ge=0.0, le=0.5)
    candles: Optional[List[NormalizedCandle]] = None


class BacktestTrade(BaseModel):
    side: Literal["BUY", "SELL"]
    entry_timestamp: int
    entry_price: float
    exit_timestamp: int
    exit_price: float
    quantity: int
    stop_loss: float
    target: float
    exit_reason: Literal["TARGET", "STOP_LOSS", "END_OF_SERIES"]
    gross_pnl: float
    charges: float
    net_pnl: float
    sample_segment: Literal["IN_SAMPLE", "OUT_OF_SAMPLE"]


class EquityPoint(BaseModel):
    timestamp: int
    equity: float
    drawdown: float


class SegmentMetrics(BaseModel):
    total_trades: int
    winning_trades: int
    losing_trades: int
    win_rate: float
    profit_factor: Optional[float] = None
    gross_profit: float
    total_charges: float
    net_profit: float
    max_drawdown: float
    max_drawdown_pct: float


class BacktestResponse(BaseModel):
    symbol: str
    exchange: str
    timeframe: Timeframe
    strategy: BacktestStrategyId
    use_ema_200_filter: bool
    candle_count: int
    overall: SegmentMetrics
    in_sample: Optional[SegmentMetrics] = None
    out_of_sample: Optional[SegmentMetrics] = None
    equity_curve: List[EquityPoint] = Field(default_factory=list)
    trades: List[BacktestTrade] = Field(default_factory=list)
    execution_assumptions: List[str] = Field(default_factory=list)
    disclaimer: str = (
        "Historical backtest results use simulated execution assumptions and do not guarantee future live performance."
    )


def _compute_segment_metrics(trades: List[BacktestTrade], initial_capital: float) -> SegmentMetrics:
    if not trades:
        return SegmentMetrics(
            total_trades=0,
            winning_trades=0,
            losing_trades=0,
            win_rate=0.0,
            profit_factor=None,
            gross_profit=0.0,
            total_charges=0.0,
            net_profit=0.0,
            max_drawdown=0.0,
            max_drawdown_pct=0.0,
        )

    wins = [t.net_pnl for t in trades if t.net_pnl > 0]
    losses = [t.net_pnl for t in trades if t.net_pnl < 0]
    gross = round(sum(t.gross_pnl for t in trades), 2)
    charges = round(sum(t.charges for t in trades), 2)
    net = round(sum(t.net_pnl for t in trades), 2)
    win_rate = round((len(wins) / len(trades)) * 100.0, 2)
    sum_losses = abs(sum(losses))
    pf = round(sum(wins) / sum_losses, 2) if sum_losses > 0 else None

    equity = initial_capital
    peak = initial_capital
    max_dd = 0.0
    max_dd_pct = 0.0
    for t in trades:
        equity += t.net_pnl
        if equity > peak:
            peak = equity
        dd = peak - equity
        if dd > max_dd:
            max_dd = dd
            max_dd_pct = (dd / peak) * 100.0 if peak > 0 else 0.0

    return SegmentMetrics(
        total_trades=len(trades),
        winning_trades=len(wins),
        losing_trades=len(losses),
        win_rate=win_rate,
        profit_factor=pf,
        gross_profit=gross,
        total_charges=charges,
        net_profit=net,
        max_drawdown=round(max_dd, 2),
        max_drawdown_pct=round(max_dd_pct, 2),
    )


def run_backtest(
    raw_candles: List[NormalizedCandle],
    req: BacktestRequest,
    charge_schedule: Optional[ChargeSchedule] = None,
) -> BacktestResponse:
    """
    Strictly causal bar-by-bar backtest engine:
    - Signal generated at closed bar `t` using only data <= `t`.
    - Trade enters at bar `t + 1` open with adverse slippage.
    - Worst-case intrabar exit: if both SL and Target fall within [low, high], SL executes first.
    """
    schedule = charge_schedule or ChargeSchedule()
    candles, _ = validate_and_normalize_candles(raw_candles, req.timeframe)
    if len(candles) < 25:
        raise ValueError("At least 25 valid closed candles are required to run a backtest.")

    # Pre-compute strictly causal indicator series
    ema9 = compute_ema_series(candles, 9)
    ema15 = compute_ema_series(candles, 15)
    ema200 = compute_ema_series(candles, 200)
    rsi14 = compute_rsi_series(candles, 14)

    # Pre-compute causal SMC + Liquidity events indexed by exact confirmation/event timestamp
    smc = compute_smc_analysis(candles, SmcConfig(swing_left=2, swing_right=2))
    liq = compute_liquidity_analysis(candles, smc, symbol=req.symbol, timeframe=req.timeframe)

    bos_by_ts: Dict[int, str] = {e.timestamp: e.direction for e in smc.bos_events}
    choch_by_ts: Dict[int, str] = {
        e.timestamp: e.direction for e in smc.choch_events if e.status == "CONFIRMED"
    }
    sweep_by_ts: Dict[int, str] = {
        s.sweep_candle_timestamp: s.direction
        for s in liq.sweeps
        if s.confirmation_status == "CONFIRMED"
    }

    split_idx = (
        int(len(candles) * (1.0 - req.out_of_sample_split_pct))
        if req.out_of_sample_split_pct > 0
        else len(candles)
    )

    slip_mult = req.slippage_bps / 10000.0
    equity = req.initial_capital
    peak_equity = req.initial_capital
    equity_curve: List[EquityPoint] = [
        EquityPoint(timestamp=candles[0].timestamp, equity=round(equity, 2), drawdown=0.0)
    ]
    trades: List[BacktestTrade] = []

    # Open position state
    in_pos = False
    pos_side: Literal["BUY", "SELL"] = "BUY"
    pos_entry_ts = 0
    pos_entry_price = 0.0
    pos_qty = 0
    pos_sl = 0.0
    pos_tgt = 0.0
    pos_segment: Literal["IN_SAMPLE", "OUT_OF_SAMPLE"] = "IN_SAMPLE"

    def _close_position(exit_ts: int, raw_exit: float, reason: Literal["TARGET", "STOP_LOSS", "END_OF_SERIES"]) -> None:
        nonlocal in_pos, equity, peak_equity
        if pos_side == "BUY":
            exec_exit = round(raw_exit * (1.0 - slip_mult), 4)
            gross = (exec_exit - pos_entry_price) * pos_qty
            buy_p, sell_p = pos_entry_price, exec_exit
        else:
            exec_exit = round(raw_exit * (1.0 + slip_mult), 4)
            gross = (pos_entry_price - exec_exit) * pos_qty
            buy_p, sell_p = exec_exit, pos_entry_price

        ch = calculate_roundtrip_charges(buy_p, sell_p, pos_qty, req.exchange, schedule)
        net = gross - ch.total_charges
        equity += net
        if equity > peak_equity:
            peak_equity = equity
        dd = peak_equity - equity

        trades.append(
            BacktestTrade(
                side=pos_side,
                entry_timestamp=pos_entry_ts,
                entry_price=round(pos_entry_price, 2),
                exit_timestamp=exit_ts,
                exit_price=round(exec_exit, 2),
                quantity=pos_qty,
                stop_loss=round(pos_sl, 2),
                target=round(pos_tgt, 2),
                exit_reason=reason,
                gross_pnl=round(gross, 2),
                charges=ch.total_charges,
                net_pnl=round(net, 2),
                sample_segment=pos_segment,
            )
        )
        equity_curve.append(EquityPoint(timestamp=exit_ts, equity=round(equity, 2), drawdown=round(dd, 2)))
        in_pos = False

    for t in range(1, len(candles)):
        bar = candles[t]

        # 1. Manage open position on bar `t` (worst-case SL checked before Target)
        if in_pos:
            if pos_side == "BUY":
                if bar.low <= pos_sl:
                    _close_position(bar.timestamp, min(bar.open, pos_sl), "STOP_LOSS")
                elif bar.high >= pos_tgt:
                    _close_position(bar.timestamp, max(bar.open, pos_tgt), "TARGET")
            else:
                if bar.high >= pos_sl:
                    _close_position(bar.timestamp, max(bar.open, pos_sl), "STOP_LOSS")
                elif bar.low <= pos_tgt:
                    _close_position(bar.timestamp, min(bar.open, pos_tgt), "TARGET")

        # 2. Evaluate entry signal at closed bar `t` -> fill on bar `t + 1` open
        if not in_pos and t + 1 < len(candles) and t >= 15:
            signal: Optional[Literal["BUY", "SELL"]] = None
            e9_curr, e9_prev = ema9[t].value, ema9[t - 1].value
            e15_curr, e15_prev = ema15[t].value, ema15[t - 1].value
            r_curr, r_prev = rsi14[t].value, rsi14[t - 1].value

            if req.strategy == "EMA_CROSSOVER" and None not in (e9_curr, e9_prev, e15_curr, e15_prev):
                if e9_prev <= e15_prev and e9_curr > e15_curr:  # type: ignore[operator]
                    signal = "BUY"
                elif e9_prev >= e15_prev and e9_curr < e15_curr:  # type: ignore[operator]
                    signal = "SELL"

            elif req.strategy == "RSI_REVERSAL" and r_curr is not None and r_prev is not None:
                if r_prev <= 30.0 < r_curr:
                    signal = "BUY"
                elif r_prev >= 70.0 > r_curr:
                    signal = "SELL"

            elif req.strategy == "VOLUME_BREAKOUT" and t >= 20:
                prior = candles[t - 20 : t]
                avg_v = sum(b.volume for b in prior) / len(prior)
                if avg_v > 0 and bar.volume >= avg_v * 1.3:
                    if bar.close > max(b.high for b in prior):
                        signal = "BUY"
                    elif bar.close < min(b.low for b in prior):
                        signal = "SELL"

            elif req.strategy == "BOS_FOLLOW":
                b_dir = bos_by_ts.get(bar.timestamp)
                if b_dir == "BULLISH":
                    signal = "BUY"
                elif b_dir == "BEARISH":
                    signal = "SELL"

            elif req.strategy == "CHOCH_REVERSAL":
                c_dir = choch_by_ts.get(bar.timestamp)
                if c_dir == "BULLISH":
                    signal = "BUY"
                elif c_dir == "BEARISH":
                    signal = "SELL"

            elif req.strategy == "LIQUIDITY_SWEEP":
                s_dir = sweep_by_ts.get(bar.timestamp)
                if s_dir == "BULLISH":
                    signal = "BUY"
                elif s_dir == "BEARISH":
                    signal = "SELL"

            elif req.strategy == "OB_REACTION":
                # Only consider OBs already discovered strictly before bar `t` and not yet mitigated before `t`
                for ob in smc.order_blocks:
                    disc_ts = ob.discovered_at_timestamp if ob.discovered_at_timestamp is not None else ob.creation_time
                    if disc_ts < bar.timestamp and (ob.mitigated_time is None or ob.mitigated_time >= bar.timestamp):
                        if ob.direction == "BULLISH" and bar.low <= ob.high and bar.close > ob.low:
                            signal = "BUY"
                            break
                        if ob.direction == "BEARISH" and bar.high >= ob.low and bar.close < ob.high:
                            signal = "SELL"
                            break

            elif req.strategy == "FVG_REACTION":
                for fvg in smc.fvgs:
                    if fvg.creation_time < bar.timestamp and fvg.status != "FILLED":
                        if fvg.direction == "BULLISH" and bar.low <= fvg.top and bar.close >= fvg.bottom:
                            signal = "BUY"
                            break
                        if fvg.direction == "BEARISH" and bar.high >= fvg.bottom and bar.close <= fvg.top:
                            signal = "SELL"
                            break

            elif req.strategy == "SR_BREAKOUT":
                # Strictly causal trailing swing high/low breakout from confirmed swings <= bar.timestamp
                conf_highs = [s.price for s in smc.swings if s.kind == "HIGH" and s.confirmed_at_timestamp < bar.timestamp]
                conf_lows = [s.price for s in smc.swings if s.kind == "LOW" and s.confirmed_at_timestamp < bar.timestamp]
                if conf_highs and bar.close > conf_highs[-1] and candles[t - 1].close <= conf_highs[-1]:
                    signal = "BUY"
                elif conf_lows and bar.close < conf_lows[-1] and candles[t - 1].close >= conf_lows[-1]:
                    signal = "SELL"

            # Optional EMA 200 trend filter
            if signal is not None and req.use_ema_200_filter:
                e200_val = ema200[t].value
                if e200_val is None:
                    signal = None
                elif signal == "BUY" and bar.close <= e200_val:
                    signal = None
                elif signal == "SELL" and bar.close >= e200_val:
                    signal = None

            if signal is not None:
                next_bar = candles[t + 1]
                raw_open = next_bar.open
                pos_side = signal
                pos_entry_ts = next_bar.timestamp
                pos_entry_price = raw_open * (1.0 + slip_mult) if signal == "BUY" else raw_open * (1.0 - slip_mult)
                sl_dist = pos_entry_price * req.stop_loss_pct
                risk_budget = max(0.0, equity * (req.risk_percent_per_trade / 100.0))
                qty = max(1, math.floor(risk_budget / sl_dist)) if sl_dist > 0 else 1
                pos_qty = qty
                pos_sl = pos_entry_price - sl_dist if signal == "BUY" else pos_entry_price + sl_dist
                pos_tgt = (
                    pos_entry_price + sl_dist * req.risk_reward_ratio
                    if signal == "BUY"
                    else pos_entry_price - sl_dist * req.risk_reward_ratio
                )
                pos_segment = "IN_SAMPLE" if (t + 1) < split_idx else "OUT_OF_SAMPLE"
                in_pos = True

    if in_pos:
        _close_position(candles[-1].timestamp, candles[-1].close, "END_OF_SERIES")

    overall = _compute_segment_metrics(trades, req.initial_capital)
    in_trades = [tr for tr in trades if tr.sample_segment == "IN_SAMPLE"]
    out_trades = [tr for tr in trades if tr.sample_segment == "OUT_OF_SAMPLE"]

    return BacktestResponse(
        symbol=req.symbol.upper(),
        exchange=req.exchange,
        timeframe=req.timeframe,
        strategy=req.strategy,
        use_ema_200_filter=req.use_ema_200_filter,
        candle_count=len(candles),
        overall=overall,
        in_sample=_compute_segment_metrics(in_trades, req.initial_capital) if req.out_of_sample_split_pct > 0 else None,
        out_of_sample=_compute_segment_metrics(out_trades, req.initial_capital) if req.out_of_sample_split_pct > 0 else None,
        equity_curve=equity_curve,
        trades=trades,
        execution_assumptions=[
            "Candle-close signal confirmation; orders fill on next bar open.",
            f"Adverse slippage of {req.slippage_bps:.1f} bps applied on both entry and exit.",
            f"NSE/BSE brokerage & statutory charges deducted per {req.exchange} schedule.",
            "Worst-case intrabar resolution: if both SL and Target touch in one bar, SL executes first.",
            f"Out-of-sample split: {int((1 - req.out_of_sample_split_pct) * 100)}% In-Sample / {int(req.out_of_sample_split_pct * 100)}% Out-of-Sample.",
        ],
    )
