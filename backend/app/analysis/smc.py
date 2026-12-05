"""Non-repainting, causal Smart Money Concepts (SMC) Engine (Section 8)."""

from typing import List, Literal, Optional

from pydantic import BaseModel, Field

from app.market_data.schemas import NormalizedCandle


class SmcConfig(BaseModel):
    swing_left: int = Field(default=2, ge=1, le=10)
    swing_right: int = Field(default=2, ge=1, le=10)
    min_fvg_pct: float = Field(default=0.0002, ge=0.0, le=0.05)


class SwingPoint(BaseModel):
    """Confirmed pivot swing point (confirmed causally at bar index + swing_right)."""

    kind: Literal["HIGH", "LOW"]
    structure_tag: Literal["HH", "HL", "LH", "LL", "SH", "SL"]
    price: float
    timestamp: int
    confirmed_at_timestamp: int
    bar_index: int


class StructureBreakEvent(BaseModel):
    """BOS or CHoCH event with strict candle-close confirmation for confirmed breaks."""

    event_type: Literal["BOS", "CHoCH"]
    direction: Literal["BULLISH", "BEARISH"]
    status: Literal["CONFIRMED", "POTENTIAL"]
    timestamp: int
    broken_level: float
    swing_timestamp: int
    close_price: float


class OrderBlock(BaseModel):
    """Institutional supply/demand Order Block with causal mitigation tracking."""

    direction: Literal["BULLISH", "BEARISH"]
    high: float
    low: float
    creation_time: int
    discovered_at_timestamp: Optional[int] = None
    status: Literal["FRESH", "MITIGATED"]
    mitigated_time: Optional[int] = None


class FairValueGap(BaseModel):
    """3-candle Fair Value Gap imbalance with causal fill status tracking."""

    direction: Literal["BULLISH", "BEARISH"]
    top: float
    bottom: float
    creation_time: int
    status: Literal["FRESH", "PARTIALLY_FILLED", "FILLED"]
    fill_percent: float = 0.0


class PremiumDiscountRange(BaseModel):
    """Dealing range based on confirmed Swing High & Swing Low with 50% equilibrium."""

    range_high: float
    range_low: float
    equilibrium: float
    current_zone: Literal["PREMIUM", "DISCOUNT", "EQUILIBRIUM"]
    position_percent: float


class SmcAnalysisOutput(BaseModel):
    """Complete SMC engine output for a candle series."""

    market_structure: Literal["BULLISH", "BEARISH", "NEUTRAL"]
    swings: List[SwingPoint] = Field(default_factory=list)
    bos_events: List[StructureBreakEvent] = Field(default_factory=list)
    choch_events: List[StructureBreakEvent] = Field(default_factory=list)
    order_blocks: List[OrderBlock] = Field(default_factory=list)
    fvgs: List[FairValueGap] = Field(default_factory=list)
    premium_discount: Optional[PremiumDiscountRange] = None
    nearest_bullish_ob: Optional[OrderBlock] = None
    nearest_bearish_ob: Optional[OrderBlock] = None
    nearest_bullish_fvg: Optional[FairValueGap] = None
    nearest_bearish_fvg: Optional[FairValueGap] = None


def compute_smc_analysis(
    candles: List[NormalizedCandle],
    config: Optional[SmcConfig] = None,
) -> SmcAnalysisOutput:
    """
    Strictly causal SMC analysis over chronological closed candles.
    Zero look-ahead bias: at bar `t`, only swings confirmed at or before `t` exist.
    """
    cfg = config or SmcConfig()
    n = len(candles)
    if n < cfg.swing_left + cfg.swing_right + 1:
        return SmcAnalysisOutput(market_structure="NEUTRAL")

    # Step 1: Identify confirmed swings with explicit confirmation index = pivot_idx + swing_right
    swings: List[SwingPoint] = []
    confirmed_by_bar: dict[int, List[SwingPoint]] = {}

    last_high: Optional[float] = None
    last_low: Optional[float] = None

    for p in range(cfg.swing_left, n - cfg.swing_right):
        c_p = candles[p]
        is_swing_high = all(c_p.high > candles[p - k].high for k in range(1, cfg.swing_left + 1)) and all(
            c_p.high >= candles[p + k].high for k in range(1, cfg.swing_right + 1)
        )
        is_swing_low = all(c_p.low < candles[p - k].low for k in range(1, cfg.swing_left + 1)) and all(
            c_p.low <= candles[p + k].low for k in range(1, cfg.swing_right + 1)
        )
        conf_idx = p + cfg.swing_right
        conf_ts = candles[conf_idx].timestamp

        if is_swing_high:
            if last_high is None:
                tag: Literal["HH", "HL", "LH", "LL", "SH", "SL"] = "SH"
            elif c_p.high > last_high:
                tag = "HH"
            else:
                tag = "LH"
            last_high = c_p.high
            sp = SwingPoint(
                kind="HIGH",
                structure_tag=tag,
                price=c_p.high,
                timestamp=c_p.timestamp,
                confirmed_at_timestamp=conf_ts,
                bar_index=p,
            )
            swings.append(sp)
            confirmed_by_bar.setdefault(conf_idx, []).append(sp)

        if is_swing_low:
            if last_low is None:
                tag_l: Literal["HH", "HL", "LH", "LL", "SH", "SL"] = "SL"
            elif c_p.low > last_low:
                tag_l = "HL"
            else:
                tag_l = "LL"
            last_low = c_p.low
            sp_l = SwingPoint(
                kind="LOW",
                structure_tag=tag_l,
                price=c_p.low,
                timestamp=c_p.timestamp,
                confirmed_at_timestamp=conf_ts,
                bar_index=p,
            )
            swings.append(sp_l)
            confirmed_by_bar.setdefault(conf_idx, []).append(sp_l)

    # Step 2: Walk forward bar-by-bar causally to detect BOS, CHoCH, Order Blocks, FVGs
    bos_events: List[StructureBreakEvent] = []
    choch_events: List[StructureBreakEvent] = []
    order_blocks: List[OrderBlock] = []
    fvgs: List[FairValueGap] = []

    active_high: Optional[SwingPoint] = None
    active_low: Optional[SwingPoint] = None
    broken_high_ts: set[int] = set()
    broken_low_ts: set[int] = set()
    potential_choch_high_ts: set[int] = set()
    potential_choch_low_ts: set[int] = set()
    bias: Literal["BULLISH", "BEARISH", "NEUTRAL"] = "NEUTRAL"

    for t in range(n):
        bar = candles[t]

        # Register any swings whose right-side confirmation completed at bar t
        for sp in confirmed_by_bar.get(t, []):
            if sp.kind == "HIGH":
                active_high = sp
            else:
                active_low = sp

        # Causal Order Block mitigation check (skip OB not yet confirmed/discovered)
        for ob in order_blocks:
            active_after = ob.discovered_at_timestamp if ob.discovered_at_timestamp is not None else ob.creation_time
            if ob.status == "FRESH" and active_after < bar.timestamp:
                if ob.direction == "BULLISH" and bar.low <= ob.high:
                    ob.status = "MITIGATED"
                    ob.mitigated_time = bar.timestamp
                elif ob.direction == "BEARISH" and bar.high >= ob.low:
                    ob.status = "MITIGATED"
                    ob.mitigated_time = bar.timestamp

        # Causal FVG fill check
        for fvg in fvgs:
            if fvg.status == "FILLED" or fvg.creation_time >= bar.timestamp:
                continue
            height = max(fvg.top - fvg.bottom, 1e-9)
            if fvg.direction == "BULLISH" and bar.low < fvg.top:
                if bar.low <= fvg.bottom:
                    fvg.status = "FILLED"
                    fvg.fill_percent = 100.0
                else:
                    pct = round(((fvg.top - bar.low) / height) * 100.0, 1)
                    fvg.fill_percent = max(fvg.fill_percent, min(99.9, pct))
                    fvg.status = "PARTIALLY_FILLED"
            elif fvg.direction == "BEARISH" and bar.high > fvg.bottom:
                if bar.high >= fvg.top:
                    fvg.status = "FILLED"
                    fvg.fill_percent = 100.0
                else:
                    pct = round(((bar.high - fvg.bottom) / height) * 100.0, 1)
                    fvg.fill_percent = max(fvg.fill_percent, min(99.9, pct))
                    fvg.status = "PARTIALLY_FILLED"

        # 3-candle FVG detection completed on closed bar t (using t-2, t-1, t)
        if t >= 2:
            c0 = candles[t - 2]
            c2 = bar
            if c2.low > c0.high and ((c2.low - c0.high) / max(c0.high, 1e-9)) >= cfg.min_fvg_pct:
                fvgs.append(
                    FairValueGap(
                        direction="BULLISH",
                        top=round(c2.low, 2),
                        bottom=round(c0.high, 2),
                        creation_time=c2.timestamp,
                        status="FRESH",
                    )
                )
            elif c2.high < c0.low and ((c0.low - c2.high) / max(c0.low, 1e-9)) >= cfg.min_fvg_pct:
                fvgs.append(
                    FairValueGap(
                        direction="BEARISH",
                        top=round(c0.low, 2),
                        bottom=round(c2.high, 2),
                        creation_time=c2.timestamp,
                        status="FRESH",
                    )
                )

        # Structure Breaks (strictly requiring candle close for confirmed BOS/CHoCH)
        if active_high is not None and active_high.timestamp not in broken_high_ts:
            if bar.close > active_high.price:
                broken_high_ts.add(active_high.timestamp)
                if bias == "BEARISH":
                    choch_events.append(
                        StructureBreakEvent(
                            event_type="CHoCH",
                            direction="BULLISH",
                            status="CONFIRMED",
                            timestamp=bar.timestamp,
                            broken_level=active_high.price,
                            swing_timestamp=active_high.timestamp,
                            close_price=bar.close,
                        )
                    )
                else:
                    bos_events.append(
                        StructureBreakEvent(
                            event_type="BOS",
                            direction="BULLISH",
                            status="CONFIRMED",
                            timestamp=bar.timestamp,
                            broken_level=active_high.price,
                            swing_timestamp=active_high.timestamp,
                            close_price=bar.close,
                        )
                    )
                bias = "BULLISH"
                # Bullish OB: last bearish candle before displacement up to bar t
                for k in range(t - 1, max(-1, active_high.bar_index - 1), -1):
                    if candles[k].close < candles[k].open:
                        order_blocks.append(
                            OrderBlock(
                                direction="BULLISH",
                                high=candles[k].high,
                                low=candles[k].low,
                                creation_time=candles[k].timestamp,
                                discovered_at_timestamp=bar.timestamp,
                                status="FRESH",
                            )
                        )
                        break
            elif bias == "BEARISH" and bar.high > active_high.price and active_high.timestamp not in potential_choch_high_ts:
                # Wick pierce without close -> Potential CHoCH only (never confirmed BOS!)
                potential_choch_high_ts.add(active_high.timestamp)
                choch_events.append(
                    StructureBreakEvent(
                        event_type="CHoCH",
                        direction="BULLISH",
                        status="POTENTIAL",
                        timestamp=bar.timestamp,
                        broken_level=active_high.price,
                        swing_timestamp=active_high.timestamp,
                        close_price=bar.close,
                    )
                )

        if active_low is not None and active_low.timestamp not in broken_low_ts:
            if bar.close < active_low.price:
                broken_low_ts.add(active_low.timestamp)
                if bias == "BULLISH":
                    choch_events.append(
                        StructureBreakEvent(
                            event_type="CHoCH",
                            direction="BEARISH",
                            status="CONFIRMED",
                            timestamp=bar.timestamp,
                            broken_level=active_low.price,
                            swing_timestamp=active_low.timestamp,
                            close_price=bar.close,
                        )
                    )
                else:
                    bos_events.append(
                        StructureBreakEvent(
                            event_type="BOS",
                            direction="BEARISH",
                            status="CONFIRMED",
                            timestamp=bar.timestamp,
                            broken_level=active_low.price,
                            swing_timestamp=active_low.timestamp,
                            close_price=bar.close,
                        )
                    )
                bias = "BEARISH"
                # Bearish OB: last bullish candle before displacement down
                for k in range(t - 1, max(-1, active_low.bar_index - 1), -1):
                    if candles[k].close > candles[k].open:
                        order_blocks.append(
                            OrderBlock(
                                direction="BEARISH",
                                high=candles[k].high,
                                low=candles[k].low,
                                creation_time=candles[k].timestamp,
                                discovered_at_timestamp=bar.timestamp,
                                status="FRESH",
                            )
                        )
                        break
            elif bias == "BULLISH" and bar.low < active_low.price and active_low.timestamp not in potential_choch_low_ts:
                potential_choch_low_ts.add(active_low.timestamp)
                choch_events.append(
                    StructureBreakEvent(
                        event_type="CHoCH",
                        direction="BEARISH",
                        status="POTENTIAL",
                        timestamp=bar.timestamp,
                        broken_level=active_low.price,
                        swing_timestamp=active_low.timestamp,
                        close_price=bar.close,
                    )
                )

    # Premium & Discount dealing range from latest confirmed swing high & swing low
    highs = [s for s in swings if s.kind == "HIGH"]
    lows = [s for s in swings if s.kind == "LOW"]
    pd_range: Optional[PremiumDiscountRange] = None
    if highs and lows:
        rh = highs[-1].price
        rl = lows[-1].price
        if rh > rl:
            eq = round((rh + rl) / 2.0, 2)
            last_close = candles[-1].close
            pos_pct = round(((last_close - rl) / (rh - rl)) * 100.0, 2)
            if 45.0 <= pos_pct <= 55.0:
                zone: Literal["PREMIUM", "DISCOUNT", "EQUILIBRIUM"] = "EQUILIBRIUM"
            elif pos_pct > 55.0:
                zone = "PREMIUM"
            else:
                zone = "DISCOUNT"
            pd_range = PremiumDiscountRange(
                range_high=rh,
                range_low=rl,
                equilibrium=eq,
                current_zone=zone,
                position_percent=pos_pct,
            )

    last_price = candles[-1].close
    fresh_bull_obs = [ob for ob in order_blocks if ob.direction == "BULLISH" and ob.status == "FRESH"]
    fresh_bear_obs = [ob for ob in order_blocks if ob.direction == "BEARISH" and ob.status == "FRESH"]
    active_bull_fvgs = [f for f in fvgs if f.direction == "BULLISH" and f.status != "FILLED"]
    active_bear_fvgs = [f for f in fvgs if f.direction == "BEARISH" and f.status != "FILLED"]

    nearest_bull_ob = min(fresh_bull_obs, key=lambda o: abs(last_price - o.high)) if fresh_bull_obs else None
    nearest_bear_ob = min(fresh_bear_obs, key=lambda o: abs(last_price - o.low)) if fresh_bear_obs else None
    nearest_bull_fvg = min(active_bull_fvgs, key=lambda f: abs(last_price - f.top)) if active_bull_fvgs else None
    nearest_bear_fvg = min(active_bear_fvgs, key=lambda f: abs(last_price - f.bottom)) if active_bear_fvgs else None

    return SmcAnalysisOutput(
        market_structure=bias,
        swings=swings,
        bos_events=bos_events,
        choch_events=choch_events,
        order_blocks=order_blocks,
        fvgs=fvgs,
        premium_discount=pd_range,
        nearest_bullish_ob=nearest_bull_ob,
        nearest_bearish_ob=nearest_bear_ob,
        nearest_bullish_fvg=nearest_bull_fvg,
        nearest_bearish_fvg=nearest_bear_fvg,
    )
