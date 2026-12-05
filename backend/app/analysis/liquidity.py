"""Advanced causal Liquidity Sweep Engine (Section 9)."""

from datetime import datetime, timezone
from typing import List, Literal, Optional
from zoneinfo import ZoneInfo

from pydantic import BaseModel, Field

from app.analysis.smc import SmcAnalysisOutput
from app.analysis.support_resistance import SupportResistanceOutput
from app.market_data.schemas import NormalizedCandle, Timeframe

IST = ZoneInfo("Asia/Kolkata")


class LiquidityConfig(BaseModel):
    """Configurable structural rules for liquidity pools & sweep confirmation."""

    equal_level_tolerance_pct: float = Field(default=0.0012, ge=0.0001, le=0.02)
    min_rejection_ratio: float = Field(default=0.35, ge=0.1, le=0.9)
    min_rvol_confirm: float = Field(default=1.3, ge=0.5, le=5.0)
    target_proximity_pct: float = Field(default=0.0015, ge=0.0002, le=0.02)


class LiquidityLevel(BaseModel):
    """BSL or SSL liquidity pool (Swing, Equal Highs/Lows, PDH/PDL, Intraday H/L)."""

    side: Literal["BSL", "SSL"]
    pool_type: Literal[
        "SWING_HIGH",
        "SWING_LOW",
        "EQUAL_HIGHS",
        "EQUAL_LOWS",
        "PDH",
        "PDL",
        "INTRADAY_HIGH",
        "INTRADAY_LOW",
    ]
    price: float
    created_timestamp: int
    status: Literal["UNSWEPT", "SWEPT"] = "UNSWEPT"
    swept_timestamp: Optional[int] = None
    label: str


class LiquiditySweepEvent(BaseModel):
    """Detected liquidity sweep (BSL SWEEP or SSL SWEEP) with confirmation details."""

    sweep_type: Literal["BSL_SWEEP", "SSL_SWEEP"]
    label: Literal["BSL SWEEP", "SSL SWEEP"]
    pool_type: str
    liquidity_level: float
    sweep_candle_timestamp: int
    sweep_extreme: float
    close_price: float
    wick_penetration: float
    wick_penetration_pct: float
    rejection_ratio: float
    volume_confirmed: bool
    structure_confirmed: bool
    confirmation_status: Literal["CONFIRMED", "POTENTIAL", "FAILED"]
    direction: Literal["BEARISH", "BULLISH"]


class LiquidityAlert(BaseModel):
    """Deduplicated liquidity event alert (Section 9.5)."""

    alert_id: str
    alert_type: Literal[
        "BSL_SWEEP",
        "SSL_SWEEP",
        "EQUAL_HIGHS_TARGETED",
        "EQUAL_LOWS_TARGETED",
        "PDH_SWEPT",
        "PDL_SWEPT",
    ]
    instrument: str
    timeframe: str
    price: float
    direction: Literal["BULLISH", "BEARISH", "NEUTRAL"]
    confirmation_status: str
    timestamp: int
    message: str


class LiquidityAnalysisOutput(BaseModel):
    """Complete Phase 7 Liquidity Sweep analysis output."""

    levels: List[LiquidityLevel] = Field(default_factory=list)
    sweeps: List[LiquiditySweepEvent] = Field(default_factory=list)
    alerts: List[LiquidityAlert] = Field(default_factory=list)
    nearest_bsl: Optional[LiquidityLevel] = None
    nearest_ssl: Optional[LiquidityLevel] = None
    latest_confirmed_sweep: Optional[LiquiditySweepEvent] = None
    summary_label: str = "No sweep"


def _build_equal_levels(
    swings: list,
    side: Literal["BSL", "SSL"],
    tolerance_pct: float,
) -> List[LiquidityLevel]:
    """Group consecutive or nearby confirmed swings within tolerance into Equal Highs / Equal Lows."""
    if len(swings) < 2:
        return []
    pools: List[LiquidityLevel] = []
    used: set[int] = set()
    for i in range(len(swings)):
        if i in used:
            continue
        anchor = swings[i]
        cluster = [anchor]
        for j in range(i + 1, len(swings)):
            if j in used:
                continue
            cand = swings[j]
            if abs(cand.price - anchor.price) / max(anchor.price, 1e-9) <= tolerance_pct:
                cluster.append(cand)
                used.add(j)
        if len(cluster) >= 2:
            used.add(i)
            latest_conf = max(s.confirmed_at_timestamp for s in cluster)
            avg_price = round(sum(s.price for s in cluster) / len(cluster), 2)
            pools.append(
                LiquidityLevel(
                    side=side,
                    pool_type="EQUAL_HIGHS" if side == "BSL" else "EQUAL_LOWS",
                    price=avg_price,
                    created_timestamp=latest_conf,
                    label=f"{'EQH' if side == 'BSL' else 'EQL'} ({len(cluster)})",
                )
            )
    return pools


def compute_liquidity_analysis(
    candles: List[NormalizedCandle],
    smc: SmcAnalysisOutput,
    sr: Optional[SupportResistanceOutput] = None,
    symbol: str = "UNKNOWN",
    timeframe: Timeframe = Timeframe.M5,
    config: Optional[LiquidityConfig] = None,
) -> LiquidityAnalysisOutput:
    """
    Strictly causal Liquidity Pool & Sweep detection.
    - Every pool becomes active only after its confirmation timestamp.
    - Breakouts that close beyond a level without reclaiming are marked FAILED (never misclassified as sweeps).
    """
    cfg = config or LiquidityConfig()
    if len(candles) < 5:
        return LiquidityAnalysisOutput(summary_label="Insufficient candles")

    levels: List[LiquidityLevel] = []

    # 1. Swing High (BSL) and Swing Low (SSL) liquidity pools
    swing_highs = [s for s in smc.swings if s.kind == "HIGH"]
    swing_lows = [s for s in smc.swings if s.kind == "LOW"]
    for sh in swing_highs:
        levels.append(
            LiquidityLevel(
                side="BSL",
                pool_type="SWING_HIGH",
                price=sh.price,
                created_timestamp=sh.confirmed_at_timestamp,
                label="BSL Swing",
            )
        )
    for sl in swing_lows:
        levels.append(
            LiquidityLevel(
                side="SSL",
                pool_type="SWING_LOW",
                price=sl.price,
                created_timestamp=sl.confirmed_at_timestamp,
                label="SSL Swing",
            )
        )

    # 2. Equal Highs & Equal Lows
    levels.extend(_build_equal_levels(swing_highs, "BSL", cfg.equal_level_tolerance_pct))
    levels.extend(_build_equal_levels(swing_lows, "SSL", cfg.equal_level_tolerance_pct))

    # 3. Previous Day High & Low + Current Session Intraday High & Low (up to prior bar)
    by_day: dict[str, List[NormalizedCandle]] = {}
    for c in candles:
        day_key = datetime.fromtimestamp(c.timestamp, tz=timezone.utc).astimezone(IST).date().isoformat()
        by_day.setdefault(day_key, []).append(c)
    sorted_days = sorted(by_day.keys())

    if len(sorted_days) >= 2:
        prev_day = by_day[sorted_days[-2]]
        curr_day_start = by_day[sorted_days[-1]][0].timestamp
        pdh_val = sr.pdh if (sr and sr.pdh is not None) else max(b.high for b in prev_day)
        pdl_val = sr.pdl if (sr and sr.pdl is not None) else min(b.low for b in prev_day)
        levels.append(
            LiquidityLevel(
                side="BSL",
                pool_type="PDH",
                price=round(pdh_val, 2),
                created_timestamp=curr_day_start - 1,
                label="PDH BSL",
            )
        )
        levels.append(
            LiquidityLevel(
                side="SSL",
                pool_type="PDL",
                price=round(pdl_val, 2),
                created_timestamp=curr_day_start - 1,
                label="PDL SSL",
            )
        )

    # Intraday Opening-Range High/Low (first 3 bars of current IST day once closed)
    if sorted_days:
        curr_day_bars = by_day[sorted_days[-1]]
        if len(curr_day_bars) >= 4:
            or_bars = curr_day_bars[:3]
            or_end_ts = or_bars[-1].timestamp
            levels.append(
                LiquidityLevel(
                    side="BSL",
                    pool_type="INTRADAY_HIGH",
                    price=round(max(b.high for b in or_bars), 2),
                    created_timestamp=or_end_ts,
                    label="Intraday ORH",
                )
            )
            levels.append(
                LiquidityLevel(
                    side="SSL",
                    pool_type="INTRADAY_LOW",
                    price=round(min(b.low for b in or_bars), 2),
                    created_timestamp=or_end_ts,
                    label="Intraday ORL",
                )
            )

    # 4. Walk causally through candles to detect sweeps & breakouts
    sweeps_map: dict[tuple[int, str, float], LiquiditySweepEvent] = {}
    pool_priority = {
        "PDH": 4,
        "PDL": 4,
        "EQUAL_HIGHS": 3,
        "EQUAL_LOWS": 3,
        "SWING_HIGH": 2,
        "SWING_LOW": 2,
        "INTRADAY_HIGH": 1,
        "INTRADAY_LOW": 1,
    }
    alerts_map: dict[str, LiquidityAlert] = {}
    bos_choch_times_bear = [
        e.timestamp
        for e in (smc.bos_events + smc.choch_events)
        if e.status == "CONFIRMED" and e.direction == "BEARISH"
    ]
    bos_choch_times_bull = [
        e.timestamp
        for e in (smc.bos_events + smc.choch_events)
        if e.status == "CONFIRMED" and e.direction == "BULLISH"
    ]

    for idx, bar in enumerate(candles):
        # Trailing 20-bar average volume up to idx - 1 (causal)
        vol_slice = candles[max(0, idx - 20) : idx]
        avg_vol = (sum(b.volume for b in vol_slice) / len(vol_slice)) if vol_slice else 0.0
        vol_ok = bool(avg_vol > 0 and bar.volume >= avg_vol * cfg.min_rvol_confirm)
        candle_range = max(bar.high - bar.low, 1e-9)

        for lvl in levels:
            if lvl.status == "SWEPT" or lvl.created_timestamp >= bar.timestamp:
                continue

            if lvl.side == "BSL" and bar.high > lvl.price:
                penetration = round(bar.high - lvl.price, 2)
                pen_pct = round((penetration / max(lvl.price, 1e-9)) * 100.0, 4)
                upper_wick = max(0.0, bar.high - max(bar.open, bar.close))
                rej_ratio = round(upper_wick / candle_range, 3)

                lvl.status = "SWEPT"
                lvl.swept_timestamp = bar.timestamp

                if bar.close < lvl.price:
                    # Strictly causal check: did a bearish BOS/CHoCH confirm on this candle?
                    struct_conf = bar.timestamp in bos_choch_times_bear
                    if rej_ratio >= cfg.min_rejection_ratio or vol_ok or struct_conf:
                        conf_status: Literal["CONFIRMED", "POTENTIAL", "FAILED"] = "CONFIRMED"
                    else:
                        conf_status = "POTENTIAL"
                else:
                    # Closed above the high -> true breakout / acceptance, NOT a successful sweep
                    struct_conf = False
                    conf_status = "FAILED"

                ev = LiquiditySweepEvent(
                    sweep_type="BSL_SWEEP",
                    label="BSL SWEEP",
                    pool_type=lvl.pool_type,
                    liquidity_level=lvl.price,
                    sweep_candle_timestamp=bar.timestamp,
                    sweep_extreme=bar.high,
                    close_price=bar.close,
                    wick_penetration=penetration,
                    wick_penetration_pct=pen_pct,
                    rejection_ratio=rej_ratio,
                    volume_confirmed=vol_ok,
                    structure_confirmed=bar.close < lvl.price and struct_conf,
                    confirmation_status=conf_status,
                    direction="BEARISH",
                )
                s_key = (bar.timestamp, "BSL_SWEEP", round(lvl.price, 2))
                prev_ev = sweeps_map.get(s_key)
                if prev_ev is None or pool_priority.get(lvl.pool_type, 0) > pool_priority.get(prev_ev.pool_type, 0):
                    sweeps_map[s_key] = ev

                if conf_status != "FAILED":
                    alert_type: Literal["BSL_SWEEP", "PDH_SWEPT"] = "PDH_SWEPT" if lvl.pool_type == "PDH" else "BSL_SWEEP"
                    aid = f"{symbol}:{timeframe.value}:{alert_type}:{lvl.price}:{bar.timestamp}"
                    alerts_map[aid] = LiquidityAlert(
                        alert_id=aid,
                        alert_type=alert_type,
                        instrument=symbol,
                        timeframe=timeframe.value,
                        price=lvl.price,
                        direction="BEARISH",
                        confirmation_status=conf_status,
                        timestamp=bar.timestamp,
                        message=f"{symbol} {timeframe.value}: {conf_status} BSL sweep above {lvl.label} ({lvl.price:.2f}), close {bar.close:.2f}.",
                    )

            elif lvl.side == "SSL" and bar.low < lvl.price:
                penetration = round(lvl.price - bar.low, 2)
                pen_pct = round((penetration / max(lvl.price, 1e-9)) * 100.0, 4)
                lower_wick = max(0.0, min(bar.open, bar.close) - bar.low)
                rej_ratio = round(lower_wick / candle_range, 3)

                lvl.status = "SWEPT"
                lvl.swept_timestamp = bar.timestamp

                if bar.close > lvl.price:
                    struct_conf = bar.timestamp in bos_choch_times_bull
                    if rej_ratio >= cfg.min_rejection_ratio or vol_ok or struct_conf:
                        conf_status = "CONFIRMED"
                    else:
                        conf_status = "POTENTIAL"
                else:
                    struct_conf = False
                    conf_status = "FAILED"

                ev = LiquiditySweepEvent(
                    sweep_type="SSL_SWEEP",
                    label="SSL SWEEP",
                    pool_type=lvl.pool_type,
                    liquidity_level=lvl.price,
                    sweep_candle_timestamp=bar.timestamp,
                    sweep_extreme=bar.low,
                    close_price=bar.close,
                    wick_penetration=penetration,
                    wick_penetration_pct=pen_pct,
                    rejection_ratio=rej_ratio,
                    volume_confirmed=vol_ok,
                    structure_confirmed=bar.close > lvl.price and struct_conf,
                    confirmation_status=conf_status,
                    direction="BULLISH",
                )
                s_key = (bar.timestamp, "SSL_SWEEP", round(lvl.price, 2))
                prev_ev = sweeps_map.get(s_key)
                if prev_ev is None or pool_priority.get(lvl.pool_type, 0) > pool_priority.get(prev_ev.pool_type, 0):
                    sweeps_map[s_key] = ev

                if conf_status != "FAILED":
                    alert_type_s: Literal["SSL_SWEEP", "PDL_SWEPT"] = "PDL_SWEPT" if lvl.pool_type == "PDL" else "SSL_SWEEP"
                    aid = f"{symbol}:{timeframe.value}:{alert_type_s}:{lvl.price}:{bar.timestamp}"
                    alerts_map[aid] = LiquidityAlert(
                        alert_id=aid,
                        alert_type=alert_type_s,
                        instrument=symbol,
                        timeframe=timeframe.value,
                        price=lvl.price,
                        direction="BULLISH",
                        confirmation_status=conf_status,
                        timestamp=bar.timestamp,
                        message=f"{symbol} {timeframe.value}: {conf_status} SSL sweep below {lvl.label} ({lvl.price:.2f}), close {bar.close:.2f}.",
                    )

    # Check Equal Highs / Equal Lows targeted alerts on latest bar
    last_bar = candles[-1]
    for lvl in levels:
        if lvl.status != "UNSWEPT":
            continue
        dist_pct = abs(last_bar.close - lvl.price) / max(lvl.price, 1e-9)
        if lvl.pool_type == "EQUAL_HIGHS" and dist_pct <= cfg.target_proximity_pct:
            aid = f"{symbol}:{timeframe.value}:EQUAL_HIGHS_TARGETED:{lvl.price}:{last_bar.timestamp}"
            alerts_map[aid] = LiquidityAlert(
                alert_id=aid,
                alert_type="EQUAL_HIGHS_TARGETED",
                instrument=symbol,
                timeframe=timeframe.value,
                price=lvl.price,
                direction="NEUTRAL",
                confirmation_status="TARGETED",
                timestamp=last_bar.timestamp,
                message=f"{symbol} approaching Equal Highs liquidity at {lvl.price:.2f}.",
            )
        elif lvl.pool_type == "EQUAL_LOWS" and dist_pct <= cfg.target_proximity_pct:
            aid = f"{symbol}:{timeframe.value}:EQUAL_LOWS_TARGETED:{lvl.price}:{last_bar.timestamp}"
            alerts_map[aid] = LiquidityAlert(
                alert_id=aid,
                alert_type="EQUAL_LOWS_TARGETED",
                instrument=symbol,
                timeframe=timeframe.value,
                price=lvl.price,
                direction="NEUTRAL",
                confirmation_status="TARGETED",
                timestamp=last_bar.timestamp,
                message=f"{symbol} approaching Equal Lows liquidity at {lvl.price:.2f}.",
            )

    sweeps = sorted(sweeps_map.values(), key=lambda s: s.sweep_candle_timestamp)
    last_close = last_bar.close
    unswept_bsl = [l for l in levels if l.side == "BSL" and l.status == "UNSWEPT" and l.price >= last_close]
    unswept_ssl = [l for l in levels if l.side == "SSL" and l.status == "UNSWEPT" and l.price <= last_close]
    nearest_bsl = min(unswept_bsl, key=lambda l: l.price - last_close) if unswept_bsl else None
    nearest_ssl = min(unswept_ssl, key=lambda l: last_close - l.price) if unswept_ssl else None

    confirmed_sweeps = [s for s in sweeps if s.confirmation_status == "CONFIRMED"]
    latest_confirmed = confirmed_sweeps[-1] if confirmed_sweeps else None
    if latest_confirmed:
        summary_label = f"{latest_confirmed.label} ({latest_confirmed.confirmation_status} @ {latest_confirmed.liquidity_level:.2f})"
    elif any(s.confirmation_status == "POTENTIAL" for s in sweeps):
        pot = [s for s in sweeps if s.confirmation_status == "POTENTIAL"][-1]
        summary_label = f"{pot.label} (POTENTIAL @ {pot.liquidity_level:.2f})"
    else:
        summary_label = "No sweep"

    alerts = sorted(alerts_map.values(), key=lambda a: a.timestamp, reverse=True)
    return LiquidityAnalysisOutput(
        levels=levels,
        sweeps=sweeps,
        alerts=alerts,
        nearest_bsl=nearest_bsl,
        nearest_ssl=nearest_ssl,
        latest_confirmed_sweep=latest_confirmed,
        summary_label=summary_label,
    )
