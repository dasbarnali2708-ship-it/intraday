"""Rule-based Intraday Trade Setup Engine with strict NO TRADE guard (Section 14)."""

from datetime import datetime, timezone
from typing import List, Literal, Optional

from pydantic import BaseModel, Field

from app.analysis.chart_service import ChartAnalysisResponse
from app.market_data.schemas import DataStatus, Timeframe
from app.market_direction.schemas import MarketDirectionReport


class SetupRuleConfig(BaseModel):
    """Configurable confirmation requirements for BUY/SELL intraday trade setups."""

    min_confirmations: int = Field(default=4, ge=2, le=7)
    min_risk_reward: float = Field(default=1.5, ge=1.0, le=5.0)
    require_market_bias_alignment: bool = False
    require_structure: bool = True
    require_liquidity_or_zone: bool = False
    require_ema_confirmation: bool = True
    require_rsi_momentum: bool = False
    require_volume_confirmation: bool = False


class TradeSetup(BaseModel):
    """Structured intraday trade setup or explicit NO_TRADE output."""

    instrument: str
    exchange: str
    timeframe: Timeframe
    direction: Literal["BUY", "SELL", "NO_TRADE"]
    data_status: DataStatus
    entry_zone_low: Optional[float] = None
    entry_zone_high: Optional[float] = None
    stop_loss: Optional[float] = None
    target_1: Optional[float] = None
    target_2: Optional[float] = None
    target_3: Optional[float] = None
    risk_reward: Optional[float] = None
    invalidation_level: Optional[float] = None
    confirmation_factors: List[str] = Field(default_factory=list)
    missing_confirmations: List[str] = Field(default_factory=list)
    no_trade_reason: Optional[str] = None
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


def generate_trade_setup(
    analysis: ChartAnalysisResponse,
    market_direction: Optional[MarketDirectionReport] = None,
    rules: Optional[SetupRuleConfig] = None,
) -> TradeSetup:
    """
    Generate BUY / SELL / NO_TRADE setup strictly from causal chart analysis and market context.
    Never invents prices or promises profitable outcomes.
    """
    cfg = rules or SetupRuleConfig()

    if not analysis.candles or not analysis.indicators or not analysis.smc:
        return TradeSetup(
            instrument=analysis.symbol,
            exchange=analysis.exchange,
            timeframe=analysis.timeframe,
            direction="NO_TRADE",
            data_status=analysis.status,
            no_trade_reason=analysis.missing_reason or "Insufficient market candle data to evaluate trade setup.",
        )

    last_bar = analysis.candles[-1]
    ind = analysis.indicators
    smc = analysis.smc
    liq = analysis.liquidity

    # Check BUY & SELL confirmation checklists
    buy_factors: List[str] = []
    sell_factors: List[str] = []

    if market_direction and market_direction.bias in {"BULLISH", "STRONG BULLISH"}:
        buy_factors.append(f"Market bias {market_direction.bias}")
    elif market_direction and market_direction.bias in {"BEARISH", "STRONG BEARISH"}:
        sell_factors.append(f"Market bias {market_direction.bias}")

    if smc.market_structure == "BULLISH":
        buy_factors.append("Bullish SMC structure")
    elif smc.market_structure == "BEARISH":
        sell_factors.append("Bearish SMC structure")

    has_ssl_sweep = bool(
        liq and any(s.sweep_type == "SSL_SWEEP" and s.confirmation_status == "CONFIRMED" for s in liq.sweeps)
    )
    has_bsl_sweep = bool(
        liq and any(s.sweep_type == "BSL_SWEEP" and s.confirmation_status == "CONFIRMED" for s in liq.sweeps)
    )
    in_bull_ob = bool(smc.nearest_bullish_ob and last_bar.low <= smc.nearest_bullish_ob.high * 1.003)
    in_bear_ob = bool(smc.nearest_bearish_ob and last_bar.high >= smc.nearest_bearish_ob.low * 0.997)

    if has_ssl_sweep or in_bull_ob:
        buy_factors.append("Confirmed SSL sweep / Bullish demand zone")
    if has_bsl_sweep or in_bear_ob:
        sell_factors.append("Confirmed BSL sweep / Bearish supply zone")

    has_bull_break = any(e.direction == "BULLISH" for e in smc.bos_events) or any(
        e.direction == "BULLISH" and e.status == "CONFIRMED" for e in smc.choch_events
    )
    has_bear_break = any(e.direction == "BEARISH" for e in smc.bos_events) or any(
        e.direction == "BEARISH" and e.status == "CONFIRMED" for e in smc.choch_events
    )
    if has_bull_break:
        buy_factors.append("Bullish BOS/CHoCH confirmed")
    if has_bear_break:
        sell_factors.append("Bearish BOS/CHoCH confirmed")

    if ind.ema_summary.short_term_momentum == "BULLISH":
        buy_factors.append("EMA 9 > EMA 15")
    elif ind.ema_summary.short_term_momentum == "BEARISH":
        sell_factors.append("EMA 9 < EMA 15")

    if ind.rsi_summary.momentum == "BULLISH" and ind.rsi_summary.zone != "OVERBOUGHT":
        buy_factors.append(f"RSI bullish momentum ({ind.rsi_summary.current})")
    elif ind.rsi_summary.momentum == "BEARISH" and ind.rsi_summary.zone != "OVERSOLD":
        sell_factors.append(f"RSI bearish momentum ({ind.rsi_summary.current})")

    rvol = ind.volume_summary.relative_volume
    if rvol is not None and rvol >= 1.2:
        if last_bar.close >= last_bar.open:
            buy_factors.append(f"Volume confirmation (RVOL {rvol})")
        else:
            sell_factors.append(f"Volume confirmation (RVOL {rvol})")

    # Decide dominant side or NO_TRADE on ambiguity
    if len(buy_factors) > len(sell_factors) and len(buy_factors) >= cfg.min_confirmations:
        candidate: Literal["BUY", "SELL"] = "BUY"
        factors = buy_factors
    elif len(sell_factors) > len(buy_factors) and len(sell_factors) >= cfg.min_confirmations:
        candidate = "SELL"
        factors = sell_factors
    else:
        return TradeSetup(
            instrument=analysis.symbol,
            exchange=analysis.exchange,
            timeframe=analysis.timeframe,
            direction="NO_TRADE",
            data_status=analysis.status,
            confirmation_factors=buy_factors if len(buy_factors) >= len(sell_factors) else sell_factors,
            no_trade_reason=(
                f"Insufficient confirmation ({max(len(buy_factors), len(sell_factors))}/{cfg.min_confirmations} "
                f"required; BUY={len(buy_factors)}, SELL={len(sell_factors)})."
            ),
        )

    # Verify mandatory rule flags
    missing_req: List[str] = []
    if cfg.require_market_bias_alignment and not any("Market bias" in f for f in factors):
        missing_req.append("Aligned macro Market Direction bias")
    if cfg.require_structure and not any("SMC structure" in f for f in factors):
        missing_req.append(f"{candidate} SMC structure")
    if cfg.require_liquidity_or_zone and not any("sweep" in f.lower() or "zone" in f.lower() for f in factors):
        missing_req.append("Confirmed sweep or Order Block zone")
    if cfg.require_ema_confirmation and not any("EMA" in f for f in factors):
        missing_req.append("EMA 9/15 confirmation")
    if cfg.require_rsi_momentum and not any("RSI" in f for f in factors):
        missing_req.append("RSI momentum confirmation")
    if cfg.require_volume_confirmation and not any("Volume" in f for f in factors):
        missing_req.append("Volume confirmation")

    if missing_req:
        return TradeSetup(
            instrument=analysis.symbol,
            exchange=analysis.exchange,
            timeframe=analysis.timeframe,
            direction="NO_TRADE",
            data_status=analysis.status,
            confirmation_factors=factors,
            missing_confirmations=missing_req,
            no_trade_reason=f"Mandatory rule(s) unmet: {', '.join(missing_req)}.",
        )

    # Compute Entry Zone, Structural Stop Loss, and R-multiple Targets
    entry_ref = last_bar.close
    recent_bars = analysis.candles[-5:]

    if candidate == "BUY":
        entry_low = round(min(entry_ref, last_bar.low + (last_bar.close - last_bar.low) * 0.35), 2)
        entry_high = round(entry_ref, 2)
        struct_lows = [s.price for s in smc.swings if s.kind == "LOW" and s.price < entry_ref]
        ob_low = smc.nearest_bullish_ob.low if (smc.nearest_bullish_ob and smc.nearest_bullish_ob.low < entry_ref) else None
        raw_sl = ob_low if ob_low is not None else (struct_lows[-1] if struct_lows else min(b.low for b in recent_bars))
        stop_loss = round(raw_sl * 0.999, 2)
        risk = max(entry_high - stop_loss, 0.0)
        if risk <= 0:
            return TradeSetup(
                instrument=analysis.symbol,
                exchange=analysis.exchange,
                timeframe=analysis.timeframe,
                direction="NO_TRADE",
                data_status=analysis.status,
                confirmation_factors=factors,
                no_trade_reason="Invalid structural stop-loss distance (risk <= 0).",
            )
        t1 = round(entry_high + 1.5 * risk, 2)
        t2 = round(entry_high + 2.5 * risk, 2)
        t3 = round(entry_high + 3.5 * risk, 2)
        rr = round((t2 - entry_high) / risk, 2)
    else:
        entry_low = round(entry_ref, 2)
        entry_high = round(max(entry_ref, last_bar.high - (last_bar.high - last_bar.close) * 0.35), 2)
        struct_highs = [s.price for s in smc.swings if s.kind == "HIGH" and s.price > entry_ref]
        ob_high = smc.nearest_bearish_ob.high if (smc.nearest_bearish_ob and smc.nearest_bearish_ob.high > entry_ref) else None
        raw_sl = ob_high if ob_high is not None else (struct_highs[-1] if struct_highs else max(b.high for b in recent_bars))
        stop_loss = round(raw_sl * 1.001, 2)
        risk = max(stop_loss - entry_low, 0.0)
        if risk <= 0:
            return TradeSetup(
                instrument=analysis.symbol,
                exchange=analysis.exchange,
                timeframe=analysis.timeframe,
                direction="NO_TRADE",
                data_status=analysis.status,
                confirmation_factors=factors,
                no_trade_reason="Invalid structural stop-loss distance (risk <= 0).",
            )
        t1 = round(entry_low - 1.5 * risk, 2)
        t2 = round(entry_low - 2.5 * risk, 2)
        t3 = round(entry_low - 3.5 * risk, 2)
        rr = round((entry_low - t2) / risk, 2)

    if rr < cfg.min_risk_reward:
        return TradeSetup(
            instrument=analysis.symbol,
            exchange=analysis.exchange,
            timeframe=analysis.timeframe,
            direction="NO_TRADE",
            data_status=analysis.status,
            confirmation_factors=factors,
            no_trade_reason=f"Risk/Reward {rr:.2f} below required minimum {cfg.min_risk_reward:.2f}.",
        )

    return TradeSetup(
        instrument=analysis.symbol,
        exchange=analysis.exchange,
        timeframe=analysis.timeframe,
        direction=candidate,
        data_status=analysis.status,
        entry_zone_low=entry_low,
        entry_zone_high=entry_high,
        stop_loss=stop_loss,
        target_1=t1,
        target_2=t2,
        target_3=t3,
        risk_reward=rr,
        invalidation_level=stop_loss,
        confirmation_factors=factors,
    )
