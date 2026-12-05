"""Combined SMC + Technical Analysis Panel generator (Section 12)."""

from typing import List, Literal, Optional

from pydantic import BaseModel, Field

from app.analysis.indicators import TechnicalIndicatorsOutput
from app.analysis.liquidity import LiquidityAnalysisOutput
from app.analysis.smc import SmcAnalysisOutput
from app.analysis.support_resistance import SupportResistanceOutput


class CombinedAnalysisSummary(BaseModel):
    """Unified side-panel summary combining SMC and Technical indicators."""

    market_structure: Literal["BULLISH", "BEARISH", "NEUTRAL"]
    ema_trend: Literal["BULLISH", "BEARISH", "MIXED", "UNAVAILABLE"]
    rsi_momentum: Literal["BULLISH", "BEARISH", "NEUTRAL", "UNAVAILABLE"]
    volume: Literal["STRONG", "AVERAGE", "WEAK", "UNAVAILABLE"]
    bos_status: str
    choch_status: str
    order_block_summary: str
    fvg_summary: str
    liquidity_summary: str
    nearest_support: Optional[float] = None
    nearest_resistance: Optional[float] = None
    premium_discount: Literal["PREMIUM", "DISCOUNT", "EQUILIBRIUM", "UNAVAILABLE"]
    final_analysis: Literal[
        "STRONG BULLISH",
        "BULLISH",
        "NEUTRAL",
        "BEARISH",
        "STRONG BEARISH",
        "UNAVAILABLE",
    ]
    explanation_points: List[str] = Field(default_factory=list)


def build_combined_analysis(
    indicators: Optional[TechnicalIndicatorsOutput],
    smc: Optional[SmcAnalysisOutput],
    sr: Optional[SupportResistanceOutput],
    liquidity: Optional[LiquidityAnalysisOutput] = None,
) -> Optional[CombinedAnalysisSummary]:
    """Synthesize causal SMC + Technical + S/R readings into an explainable summary."""
    if not indicators or not smc:
        return None

    reasons: List[str] = []
    score = 0.0

    # 1. Market structure
    if smc.market_structure == "BULLISH":
        score += 2.0
        reasons.append("SMC market structure is BULLISH (confirmed higher close break).")
    elif smc.market_structure == "BEARISH":
        score -= 2.0
        reasons.append("SMC market structure is BEARISH (confirmed lower close break).")
    else:
        reasons.append("SMC market structure is NEUTRAL (no confirmed directional break).")

    # 2. EMA Trend
    ema_label = indicators.ema_summary.ema_trend_label
    if ema_label == "BULLISH":
        score += 1.5
        reasons.append(
            f"EMA trend is BULLISH (EMA{indicators.ema_summary.ema_fast_period} > EMA{indicators.ema_summary.ema_mid_period})."
        )
    elif ema_label == "BEARISH":
        score -= 1.5
        reasons.append(
            f"EMA trend is BEARISH (EMA{indicators.ema_summary.ema_fast_period} < EMA{indicators.ema_summary.ema_mid_period})."
        )
    else:
        reasons.append(f"EMA trend is {ema_label}.")

    # 3. RSI Momentum
    rsi_mom = indicators.rsi_summary.momentum
    if rsi_mom == "BULLISH":
        score += 1.0
        reasons.append(f"RSI ({indicators.rsi_summary.current}) holds above 50 ({indicators.rsi_summary.zone}).")
    elif rsi_mom == "BEARISH":
        score -= 1.0
        reasons.append(f"RSI ({indicators.rsi_summary.current}) holds below 50 ({indicators.rsi_summary.zone}).")

    # 4. BOS & CHoCH
    last_bos = smc.bos_events[-1] if smc.bos_events else None
    confirmed_chochs = [c for c in smc.choch_events if c.status == "CONFIRMED"]
    last_choch = confirmed_chochs[-1] if confirmed_chochs else (smc.choch_events[-1] if smc.choch_events else None)

    bos_str = (
        f"Detected ({last_bos.direction} @ {last_bos.broken_level:.2f})"
        if last_bos
        else "Not detected"
    )
    if last_choch:
        choch_str = f"Detected ({last_choch.status} {last_choch.direction} @ {last_choch.broken_level:.2f})"
        if last_choch.status == "CONFIRMED":
            score += 0.75 if last_choch.direction == "BULLISH" else -0.75
    else:
        choch_str = "Not detected"

    # 5. Order Block & FVG
    ob_parts: List[str] = []
    if smc.nearest_bullish_ob:
        ob_parts.append(f"Bull OB [{smc.nearest_bullish_ob.low:.2f}–{smc.nearest_bullish_ob.high:.2f}]")
    if smc.nearest_bearish_ob:
        ob_parts.append(f"Bear OB [{smc.nearest_bearish_ob.low:.2f}–{smc.nearest_bearish_ob.high:.2f}]")
    ob_str = " | ".join(ob_parts) if ob_parts else "No fresh Order Block"

    fvg_parts: List[str] = []
    if smc.nearest_bullish_fvg:
        fvg_parts.append(
            f"Bull FVG [{smc.nearest_bullish_fvg.bottom:.2f}–{smc.nearest_bullish_fvg.top:.2f}] ({smc.nearest_bullish_fvg.status})"
        )
    if smc.nearest_bearish_fvg:
        fvg_parts.append(
            f"Bear FVG [{smc.nearest_bearish_fvg.bottom:.2f}–{smc.nearest_bearish_fvg.top:.2f}] ({smc.nearest_bearish_fvg.status})"
        )
    fvg_str = " | ".join(fvg_parts) if fvg_parts else "No unfilled FVG"

    pd_zone: Literal["PREMIUM", "DISCOUNT", "EQUILIBRIUM", "UNAVAILABLE"] = (
        smc.premium_discount.current_zone if smc.premium_discount else "UNAVAILABLE"
    )
    if smc.premium_discount:
        reasons.append(
            f"Price sits in {pd_zone} zone ({smc.premium_discount.position_percent:.1f}% of range "
            f"[{smc.premium_discount.range_low:.2f}–{smc.premium_discount.range_high:.2f}], EQ {smc.premium_discount.equilibrium:.2f})."
        )

    if indicators.volume_summary.breakout_status == "BREAKOUT_CONFIRMED":
        score += 0.75
        reasons.append(f"Volume breakout confirmed (RVOL {indicators.volume_summary.relative_volume}).")
    elif indicators.volume_summary.breakout_status == "BREAKDOWN_CONFIRMED":
        score -= 0.75
        reasons.append(f"Volume breakdown confirmed (RVOL {indicators.volume_summary.relative_volume}).")
    elif indicators.volume_summary.breakout_status == "LOW_VOLUME_BREAKOUT_WARNING":
        reasons.append("Low-volume breakout warning: exercise caution on follow-through.")

    # 6. Liquidity Sweep context
    liq_str = liquidity.summary_label if liquidity else "No sweep"
    if liquidity and liquidity.latest_confirmed_sweep:
        sw = liquidity.latest_confirmed_sweep
        if sw.sweep_type == "SSL_SWEEP":
            score += 1.0
            reasons.append(
                f"Confirmed SSL SWEEP below {sw.liquidity_level:.2f} (wick rejection {sw.rejection_ratio:.0%}) supports bullish reversal/continuation."
            )
        else:
            score -= 1.0
            reasons.append(
                f"Confirmed BSL SWEEP above {sw.liquidity_level:.2f} (wick rejection {sw.rejection_ratio:.0%}) signals supply-side liquidity grab."
            )

    if score >= 3.5:
        final_bias: Literal["STRONG BULLISH", "BULLISH", "NEUTRAL", "BEARISH", "STRONG BEARISH", "UNAVAILABLE"] = "STRONG BULLISH"
    elif score >= 1.5:
        final_bias = "BULLISH"
    elif score <= -3.5:
        final_bias = "STRONG BEARISH"
    elif score <= -1.5:
        final_bias = "BEARISH"
    else:
        final_bias = "NEUTRAL"

    return CombinedAnalysisSummary(
        market_structure=smc.market_structure,
        ema_trend=ema_label,
        rsi_momentum=rsi_mom,
        volume=indicators.volume_summary.strength,
        bos_status=bos_str,
        choch_status=choch_str,
        order_block_summary=ob_str,
        fvg_summary=fvg_str,
        liquidity_summary=liq_str,
        nearest_support=sr.nearest_support if sr else None,
        nearest_resistance=sr.nearest_resistance if sr else None,
        premium_discount=pd_zone,
        final_analysis=final_bias,
        explanation_points=reasons,
    )
