"""Transparent 0-100 weighted Market Direction Confirmation Engine (Section 4 & 15)."""

import asyncio
from typing import Dict, List, Optional, Tuple

from sqlalchemy.orm import Session

from app.analysis.smc import compute_smc_analysis
from app.db.models import UserSetting
from app.market_data.adapters.gift_nifty import evaluate_gift_nifty_opening
from app.market_data.adapters.india_vix import classify_india_vix_trend
from app.market_data.overview import build_bse_overview, build_global_overview, build_nse_overview
from app.market_data.registry import DataSourceRegistry
from app.market_data.schemas import (
    DataStatus,
    MarketBreadthData,
    NormalizedCandle,
    NormalizedQuote,
    Timeframe,
)
from app.market_direction.schemas import (
    DirectionEngineConfig,
    DirectionFactorConfig,
    DirectionFactorId,
    FactorEvaluation,
    MarketBiasLabel,
    MarketDirectionReport,
    PreMarketBriefing,
)

DIRECTION_CONFIG_SETTING_KEY = "market_direction_config"


def default_direction_config() -> DirectionEngineConfig:
    """Default weights following the Section 4 analysis sequence (sum = 100)."""
    return DirectionEngineConfig(
        min_active_weight_pct=25.0,
        factors=[
            DirectionFactorConfig(
                factor_id="global_markets",
                order=1,
                label="Global Markets (US & Europe)",
                enabled=True,
                weight=10.0,
                description="US (Dow, S&P 500, NASDAQ, Russell 2000) & European (DAX, FTSE, CAC) directional tone.",
            ),
            DirectionFactorConfig(
                factor_id="asian_markets",
                order=2,
                label="Asian Markets",
                enabled=True,
                weight=8.0,
                description="Nikkei 225, Hang Seng, Shanghai Composite, and KOSPI session alignment.",
            ),
            DirectionFactorConfig(
                factor_id="india_vix",
                order=3,
                label="India VIX Regime",
                enabled=True,
                weight=6.0,
                description="Volatility stability modifier (rising VIX lowers conviction, never auto-bearish).",
            ),
            DirectionFactorConfig(
                factor_id="gift_nifty",
                order=4,
                label="GIFT NIFTY",
                enabled=True,
                weight=8.0,
                description="Offshore futures gap vs. NIFTY 50 previous close (indicative cue only).",
            ),
            DirectionFactorConfig(
                factor_id="nifty_50",
                order=5,
                label="NSE NIFTY 50",
                enabled=True,
                weight=18.0,
                description="Primary NSE cash benchmark percentage change and intraday position.",
            ),
            DirectionFactorConfig(
                factor_id="sensex",
                order=6,
                label="BSE SENSEX",
                enabled=True,
                weight=12.0,
                description="Primary BSE benchmark directional confirmation.",
            ),
            DirectionFactorConfig(
                factor_id="market_breadth",
                order=7,
                label="NSE/BSE Market Breadth",
                enabled=True,
                weight=12.0,
                description="Advance/Decline participation ratio across Indian cash equities.",
            ),
            DirectionFactorConfig(
                factor_id="intraday_price_action",
                order=8,
                label="Intraday Price Action",
                enabled=True,
                weight=14.0,
                description="NIFTY 50 5m candle momentum (close vs session open and recent 3-bar drift).",
            ),
            DirectionFactorConfig(
                factor_id="smc_structure",
                order=9,
                label="SMC Market Structure",
                enabled=True,
                weight=12.0,
                description="Confirmed swing structure (HH/HL vs LH/LL) on NIFTY 50 5m bars.",
            ),
        ],
    )


def load_direction_config(db: Session) -> DirectionEngineConfig:
    """Load persisted direction engine config from DB, or return defaults."""
    row = db.get(UserSetting, DIRECTION_CONFIG_SETTING_KEY)
    if not row or not row.value_json:
        return default_direction_config()
    try:
        return DirectionEngineConfig(**row.value_json)
    except Exception:
        return default_direction_config()


def save_direction_config(db: Session, config: DirectionEngineConfig) -> DirectionEngineConfig:
    """Persist validated direction engine config in DB."""
    ordered = sorted(config.factors, key=lambda f: f.order)
    clean = DirectionEngineConfig(factors=ordered, min_active_weight_pct=config.min_active_weight_pct)
    row = db.get(UserSetting, DIRECTION_CONFIG_SETTING_KEY)
    if row is None:
        row = UserSetting(key=DIRECTION_CONFIG_SETTING_KEY, value_json=clean.model_dump(mode="json"))
        db.add(row)
    else:
        row.value_json = clean.model_dump(mode="json")
    db.commit()
    return clean


def _clamp(val: float, lo: float = -1.0, hi: float = 1.0) -> float:
    return max(lo, min(hi, val))


def _signal_from_pct(pct: Optional[float], scale_pct: float = 1.5) -> Optional[float]:
    if pct is None:
        return None
    return round(_clamp(pct / scale_pct), 4)


def _worst_status(statuses: List[DataStatus]) -> DataStatus:
    if not statuses:
        return DataStatus.DATA_UNAVAILABLE
    if any(s == DataStatus.LIVE_DATA for s in statuses):
        return DataStatus.DELAYED_DATA if any(s == DataStatus.DELAYED_DATA for s in statuses) else DataStatus.LIVE_DATA
    for candidate in (DataStatus.DELAYED_DATA, DataStatus.DEMO_DATA, DataStatus.MARKET_CLOSED):
        if candidate in statuses:
            return candidate
    return DataStatus.DATA_UNAVAILABLE


def _eval_quote_group(quotes: List[NormalizedQuote], label: str) -> Tuple[Optional[float], DataStatus, str]:
    valid = [q for q in quotes if q.last_price is not None and q.change_percent is not None and q.asset_class != "VOLATILITY"]
    if not valid:
        return None, DataStatus.DATA_UNAVAILABLE, f"No active {label} quotes available."
    avg_pct = sum(q.change_percent or 0.0 for q in valid) / len(valid)
    sig = _signal_from_pct(avg_pct, scale_pct=1.2)
    status = _worst_status([q.status for q in valid])
    return sig, status, f"{len(valid)}/{len(quotes)} {label} indices active; avg move {avg_pct:+.2f}%."


def _eval_india_vix(vix_quote: NormalizedQuote) -> Tuple[Optional[float], DataStatus, str]:
    analysis = classify_india_vix_trend(vix_quote)
    if analysis.volatility_trend == "UNAVAILABLE":
        return None, vix_quote.status, analysis.interpretation_note
    # Per Section 3.4 & 4: Rising VIX is NOT bearish; it signals neutral/cautious volatility regime.
    if analysis.volatility_trend == "FALLING_VOLATILITY":
        return 0.25, vix_quote.status, f"Falling India VIX ({vix_quote.change_percent:+.2f}%) supports calmer directional follow-through."
    if analysis.volatility_trend == "RISING_VOLATILITY":
        return 0.0, vix_quote.status, f"Rising India VIX ({vix_quote.change_percent:+.2f}%) signals higher swing risk (neutral directional bias)."
    return 0.1, vix_quote.status, f"Stable India VIX ({vix_quote.change_percent:+.2f}%)."


def _eval_gift_nifty(gift_quote: NormalizedQuote, nifty_prev_close: Optional[float]) -> Tuple[Optional[float], DataStatus, str]:
    analysis = evaluate_gift_nifty_opening(gift_quote, nifty_prev_close)
    if analysis.opening_indication == "UNAVAILABLE":
        return None, gift_quote.status, "GIFT NIFTY or NIFTY 50 previous close unavailable."
    sig = _signal_from_pct(analysis.implied_gap_percent, scale_pct=1.0)
    return sig, gift_quote.status, (
        f"{analysis.opening_indication.replace('_', ' ')} ({analysis.implied_gap_points:+.2f} pts / "
        f"{analysis.implied_gap_percent:+.2f}% vs NIFTY prev close; indicative cue only)."
    )


def _eval_single_index(quote: Optional[NormalizedQuote], name: str) -> Tuple[Optional[float], DataStatus, str]:
    if not quote or quote.last_price is None or quote.change_percent is None:
        return None, quote.status if quote else DataStatus.DATA_UNAVAILABLE, f"{name} quote unavailable."
    sig = _signal_from_pct(quote.change_percent, scale_pct=1.25)
    return sig, quote.status, f"{name} at {quote.last_price:,.2f} ({quote.change_percent:+.2f}%)."


def _eval_breadth(nse_breadth: MarketBreadthData, bse_breadth: MarketBreadthData) -> Tuple[Optional[float], DataStatus, str]:
    ratios: List[float] = []
    statuses: List[DataStatus] = []
    for b in (nse_breadth, bse_breadth):
        if b.advances is not None and b.declines is not None and (b.advances + b.declines) > 0:
            net_ratio = (b.advances - b.declines) / float(b.advances + b.declines)
            ratios.append(net_ratio)
            statuses.append(b.status)
    if not ratios:
        return None, DataStatus.DATA_UNAVAILABLE, "NSE and BSE Advance/Decline breadth data unavailable."
    avg_net = sum(ratios) / len(ratios)
    sig = round(_clamp(avg_net * 1.5), 4)
    return sig, _worst_status(statuses), f"Net Advance-Decline ratio score {avg_net:+.2f} across {len(ratios)} exchange(s)."


def _eval_intraday_price_action(candles: List[NormalizedCandle], status: DataStatus) -> Tuple[Optional[float], DataStatus, str]:
    if len(candles) < 3:
        return None, status if candles else DataStatus.DATA_UNAVAILABLE, "Insufficient intraday candles (need >= 3 closed bars) for price action."
    first_open = candles[0].open
    last_close = candles[-1].close
    recent_close = candles[-3].close
    session_pct = ((last_close - first_open) / first_open) * 100.0 if first_open else 0.0
    momentum_pct = ((last_close - recent_close) / recent_close) * 100.0 if recent_close else 0.0
    blended_pct = 0.65 * session_pct + 0.35 * momentum_pct
    sig = _signal_from_pct(blended_pct, scale_pct=1.0)
    return sig, status, f"Session drift {session_pct:+.2f}%, last 3-bar momentum {momentum_pct:+.2f}%."


def _eval_smc_structure(candles: List[NormalizedCandle], status: DataStatus) -> Tuple[Optional[float], DataStatus, str]:
    """Evaluate SMC market structure using the shared causal Phase 6 SMC engine."""
    if len(candles) < 11:
        return None, status if candles else DataStatus.DATA_UNAVAILABLE, "Insufficient candles (need >= 11 bars) for SMC structure."
    smc = compute_smc_analysis(candles)
    if smc.market_structure == "BULLISH":
        return 0.85, status, f"SMC structure BULLISH ({len(smc.bos_events)} BOS, {len(smc.choch_events)} CHoCH)."
    if smc.market_structure == "BEARISH":
        return -0.85, status, f"SMC structure BEARISH ({len(smc.bos_events)} BOS, {len(smc.choch_events)} CHoCH)."
    return 0.0, status, "SMC structure NEUTRAL (awaiting confirmed close BOS/CHoCH)."


def classify_bias(score: Optional[float], active_weight_pct: float, min_active_weight_pct: float) -> MarketBiasLabel:
    """Map normalized 0..100 confirmation score to final market bias label."""
    if score is None or active_weight_pct < min_active_weight_pct:
        return "INSUFFICIENT DATA"
    if score >= 75.0:
        return "STRONG BULLISH"
    if score >= 60.0:
        return "BULLISH"
    if score > 40.0:
        return "NEUTRAL"
    if score > 25.0:
        return "BEARISH"
    return "STRONG BEARISH"


def compute_direction_report(
    config: DirectionEngineConfig,
    factor_inputs: Dict[DirectionFactorId, Tuple[Optional[float], DataStatus, str]],
) -> MarketDirectionReport:
    """
    Pure scoring function:
    1. Normalizes weights across enabled factors so enabled weights sum to 100%.
    2. Re-normalizes effective weights across enabled factors that have available data.
    3. Flags missing data, delayed data, and conflicting directional signals.
    4. Returns INSUFFICIENT DATA if active available weight < min_active_weight_pct.
    """
    ordered_cfg = sorted(config.factors, key=lambda f: f.order)
    enabled_total_raw = sum(f.weight for f in ordered_cfg if f.enabled and f.weight > 0)

    prelim: List[tuple[DirectionFactorConfig, float, Optional[float], DataStatus, str]] = []
    available_norm_weight_sum = 0.0
    missing_warnings: List[str] = []
    delayed_warnings: List[str] = []

    for fcfg in ordered_cfg:
        norm_w = (fcfg.weight / enabled_total_raw * 100.0) if (fcfg.enabled and enabled_total_raw > 0) else 0.0
        if not fcfg.enabled or fcfg.weight <= 0:
            prelim.append((fcfg, 0.0, None, DataStatus.DATA_UNAVAILABLE, "Disabled by user configuration."))
            continue

        sig, status, reason = factor_inputs.get(
            fcfg.factor_id,
            (None, DataStatus.DATA_UNAVAILABLE, "No input supplied."),
        )
        if sig is None:
            missing_warnings.append(f"{fcfg.label}: {reason}")
        else:
            available_norm_weight_sum += norm_w
            if status == DataStatus.DELAYED_DATA:
                delayed_warnings.append(f"{fcfg.label} is using DELAYED DATA.")
            elif status == DataStatus.DEMO_DATA:
                delayed_warnings.append(f"{fcfg.label} is using DEMO DATA (simulated).")

        prelim.append((fcfg, norm_w, sig, status, reason))

    evaluations: List[FactorEvaluation] = []
    total_score = 0.0
    bullish_labels: List[str] = []
    bearish_labels: List[str] = []
    available_count = 0

    for fcfg, norm_w, sig, status, reason in prelim:
        if not fcfg.enabled or fcfg.weight <= 0:
            evaluations.append(
                FactorEvaluation(
                    factor_id=fcfg.factor_id,
                    order=fcfg.order,
                    label=fcfg.label,
                    enabled=False,
                    raw_weight=fcfg.weight,
                    normalized_weight_pct=0.0,
                    effective_weight_pct=0.0,
                    stance="DISABLED",
                    data_status=DataStatus.DATA_UNAVAILABLE,
                    reason=reason,
                )
            )
            continue

        if sig is None or available_norm_weight_sum <= 0:
            evaluations.append(
                FactorEvaluation(
                    factor_id=fcfg.factor_id,
                    order=fcfg.order,
                    label=fcfg.label,
                    enabled=True,
                    raw_weight=fcfg.weight,
                    normalized_weight_pct=round(norm_w, 2),
                    effective_weight_pct=0.0,
                    stance="UNAVAILABLE",
                    data_status=status,
                    reason=reason,
                )
            )
            continue

        available_count += 1
        eff_w = (norm_w / available_norm_weight_sum) * 100.0
        factor_score = round((sig + 1.0) * 50.0, 2)  # -1..+1 mapped linearly to 0..100
        contrib = round((eff_w / 100.0) * factor_score, 2)
        total_score += contrib

        if sig >= 0.15:
            stance = "BULLISH"
            bullish_labels.append(fcfg.label)
        elif sig <= -0.15:
            stance = "BEARISH"
            bearish_labels.append(fcfg.label)
        else:
            stance = "NEUTRAL"

        evaluations.append(
            FactorEvaluation(
                factor_id=fcfg.factor_id,
                order=fcfg.order,
                label=fcfg.label,
                enabled=True,
                raw_weight=fcfg.weight,
                normalized_weight_pct=round(norm_w, 2),
                effective_weight_pct=round(eff_w, 2),
                directional_signal=round(sig, 4),
                factor_score=factor_score,
                weighted_contribution=contrib,
                stance=stance,  # type: ignore[arg-type]
                data_status=status,
                reason=reason,
            )
        )

    conflicts: List[str] = []
    if bullish_labels and bearish_labels:
        conflicts.append(
            f"Signal divergence detected: Bullish [{', '.join(bullish_labels)}] vs Bearish [{', '.join(bearish_labels)}]."
        )

    coverage = round(available_norm_weight_sum, 2)
    enabled_count = sum(1 for f in ordered_cfg if f.enabled and f.weight > 0)
    sufficient = available_count > 0 and coverage >= config.min_active_weight_pct
    final_score = round(total_score, 2) if sufficient else None
    bias = classify_bias(final_score, coverage, config.min_active_weight_pct)

    if not sufficient:
        explanation = (
            f"Insufficient data: only {coverage:.1f}% of enabled factor weight ({available_count}/{enabled_count} "
            f"enabled factors) is available, below the required {config.min_active_weight_pct:.1f}% threshold."
        )
    else:
        explanation = (
            f"Weighted confirmation score = {final_score:.2f}/100 across {available_count}/{enabled_count} enabled "
            f"factors ({coverage:.1f}% enabled-weight coverage, re-normalized to 100% effective weight). "
            f"Formula: sum(effective_weight_pct / 100 * factor_score_0_100)."
        )

    return MarketDirectionReport(
        score=final_score,
        bias=bias,
        active_weight_coverage_pct=coverage,
        enabled_factor_count=enabled_count,
        available_factor_count=available_count,
        factors=evaluations,
        conflicting_signals=conflicts,
        missing_data_warnings=missing_warnings,
        delayed_data_warnings=delayed_warnings,
        calculation_explanation=explanation,
    )


async def evaluate_market_direction(
    registry: DataSourceRegistry,
    config: DirectionEngineConfig,
) -> MarketDirectionReport:
    """Gather all 9 analytical inputs from DataSourceRegistry and run the confirmation engine."""
    global_ov, nse_ov, bse_ov, nifty_candles_series = await asyncio.gather(
        build_global_overview(registry),
        build_nse_overview(registry),
        build_bse_overview(registry),
        registry.get_candles("NIFTY 50", Timeframe.M5, limit=100),
    )
    gift_quote = next(
        (q for q in global_ov.asian_markets if q.symbol == "GIFT NIFTY"),
        await registry.get_quote("GIFT NIFTY"),
    )
    nifty_quote = next((q for q in nse_ov.indices if q.symbol == "NIFTY 50"), None)
    sensex_quote = next((q for q in bse_ov.indices if q.symbol == "SENSEX"), None)
    asian_non_gift = [q for q in global_ov.asian_markets if q.symbol != "GIFT NIFTY"]

    inputs: Dict[DirectionFactorId, Tuple[Optional[float], DataStatus, str]] = {
        "global_markets": _eval_quote_group(global_ov.us_markets + global_ov.european_markets, "US/Europe"),
        "asian_markets": _eval_quote_group(asian_non_gift, "Asian"),
        "india_vix": _eval_india_vix(nse_ov.india_vix.quote),
        "gift_nifty": _eval_gift_nifty(gift_quote, nifty_quote.previous_close if nifty_quote else None),
        "nifty_50": _eval_single_index(nifty_quote, "NIFTY 50"),
        "sensex": _eval_single_index(sensex_quote, "SENSEX"),
        "market_breadth": _eval_breadth(nse_ov.breadth, bse_ov.breadth),
        "intraday_price_action": _eval_intraday_price_action(nifty_candles_series.candles, nifty_candles_series.status),
        "smc_structure": _eval_smc_structure(nifty_candles_series.candles, nifty_candles_series.status),
    }
    return compute_direction_report(config, inputs)


async def build_pre_market_briefing(registry: DataSourceRegistry) -> PreMarketBriefing:
    """Generate pre-market opening briefing separate from confirmed intraday bias (Section 15)."""
    global_ov = await build_global_overview(registry)
    nifty_quote = await registry.get_quote("NIFTY 50")
    sensex_quote = await registry.get_quote("SENSEX")
    vix_quote = await registry.get_quote("INDIA VIX")
    gift_quote = next(
        (q for q in global_ov.asian_markets if q.symbol == "GIFT NIFTY"),
        await registry.get_quote("GIFT NIFTY"),
    )
    gift_eval = evaluate_gift_nifty_opening(gift_quote, nifty_quote.previous_close)

    # Pre-market expected bias uses ONLY offshore/global + GIFT NIFTY + VIX (never intraday cash signals)
    pre_cfg = DirectionEngineConfig(
        min_active_weight_pct=25.0,
        factors=[
            f
            for f in default_direction_config().factors
            if f.factor_id in {"global_markets", "asian_markets", "india_vix", "gift_nifty"}
        ],
    )
    asian_non_gift = [q for q in global_ov.asian_markets if q.symbol != "GIFT NIFTY"]
    pre_inputs: Dict[DirectionFactorId, Tuple[Optional[float], DataStatus, str]] = {
        "global_markets": _eval_quote_group(global_ov.us_markets + global_ov.european_markets, "US/Europe"),
        "asian_markets": _eval_quote_group(asian_non_gift, "Asian"),
        "india_vix": _eval_india_vix(vix_quote),
        "gift_nifty": _eval_gift_nifty(gift_quote, nifty_quote.previous_close),
    }
    pre_report = compute_direction_report(pre_cfg, pre_inputs)

    global_summary: Dict[str, Optional[float]] = {
        q.symbol: q.change_percent for q in (global_ov.us_markets + asian_non_gift)
    }

    return PreMarketBriefing(
        expected_opening=gift_eval.opening_indication,
        expected_bias=pre_report.bias,
        gift_nifty_gap_points=gift_eval.implied_gap_points,
        gift_nifty_gap_percent=gift_eval.implied_gap_percent,
        nifty_previous_close=nifty_quote.previous_close,
        sensex_previous_close=sensex_quote.previous_close,
        india_vix_value=vix_quote.last_price,
        global_summary=global_summary,
        missing_warnings=pre_report.missing_data_warnings,
    )
