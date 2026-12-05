"""Causal, non-repainting technical indicators: EMA, Wilder RSI + divergence, and Volume analysis (Section 7)."""

from typing import List, Literal, Optional

from pydantic import BaseModel, Field

from app.market_data.schemas import NormalizedCandle


class IndicatorPoint(BaseModel):
    """Single time-aligned indicator output point."""

    timestamp: int
    value: Optional[float] = None


class DivergenceEvent(BaseModel):
    """Confirmed non-repainting RSI divergence detected on closed pivot swings."""

    kind: Literal["BULLISH_DIVERGENCE", "BEARISH_DIVERGENCE"]
    timestamp: int
    price: float
    rsi: float
    prior_timestamp: int
    prior_price: float
    prior_rsi: float


class EmaSummary(BaseModel):
    ema_fast_period: int = 9
    ema_mid_period: int = 15
    ema_trend_period: int = 200
    ema_fast_current: Optional[float] = None
    ema_mid_current: Optional[float] = None
    ema_trend_current: Optional[float] = None
    short_term_momentum: Literal["BULLISH", "BEARISH", "NEUTRAL", "UNAVAILABLE"] = "UNAVAILABLE"
    long_term_trend: Literal["BULLISH", "BEARISH", "NEUTRAL", "UNAVAILABLE"] = "UNAVAILABLE"
    ema_trend_label: Literal["BULLISH", "BEARISH", "MIXED", "UNAVAILABLE"] = "UNAVAILABLE"
    note: str = "EMA crossover alone is never treated as a standalone trade signal."


class RsiSummary(BaseModel):
    period: int = 14
    overbought_level: float = 70.0
    oversold_level: float = 30.0
    current: Optional[float] = None
    momentum: Literal["BULLISH", "BEARISH", "NEUTRAL", "UNAVAILABLE"] = "UNAVAILABLE"
    zone: Literal["OVERBOUGHT", "OVERSOLD", "NEUTRAL", "UNAVAILABLE"] = "UNAVAILABLE"
    divergences: List[DivergenceEvent] = Field(default_factory=list)


class VolumeSummary(BaseModel):
    current_volume: Optional[float] = None
    average_volume: Optional[float] = None
    relative_volume: Optional[float] = None
    is_volume_spike: bool = False
    strength: Literal["STRONG", "AVERAGE", "WEAK", "UNAVAILABLE"] = "UNAVAILABLE"
    breakout_status: Literal[
        "BREAKOUT_CONFIRMED",
        "BREAKDOWN_CONFIRMED",
        "LOW_VOLUME_BREAKOUT_WARNING",
        "NONE",
        "UNAVAILABLE",
    ] = "UNAVAILABLE"
    volume_is_proxy: bool = False
    note: str = ""


class TechnicalIndicatorsOutput(BaseModel):
    ema_fast: List[IndicatorPoint]
    ema_mid: List[IndicatorPoint]
    ema_trend: List[IndicatorPoint]
    rsi: List[IndicatorPoint]
    ema_summary: EmaSummary
    rsi_summary: RsiSummary
    volume_summary: VolumeSummary


def compute_ema_series(candles: List[NormalizedCandle], period: int) -> List[IndicatorPoint]:
    """
    Causal SMA-seeded Exponential Moving Average:
    - First valid point at index `period - 1` = SMA of closes[0:period].
    - Subsequent points: close * k + prev_ema * (1 - k), where k = 2 / (period + 1).
    """
    if period < 1:
        raise ValueError("EMA period must be >= 1")
    n = len(candles)
    out: List[IndicatorPoint] = [IndicatorPoint(timestamp=c.timestamp, value=None) for c in candles]
    if n < period:
        return out

    k = 2.0 / (period + 1.0)
    seed = sum(c.close for c in candles[:period]) / float(period)
    out[period - 1] = IndicatorPoint(timestamp=candles[period - 1].timestamp, value=round(seed, 4))
    prev = seed
    for i in range(period, n):
        curr = candles[i].close * k + prev * (1.0 - k)
        out[i] = IndicatorPoint(timestamp=candles[i].timestamp, value=round(curr, 4))
        prev = curr
    return out


def compute_rsi_series(candles: List[NormalizedCandle], period: int = 14) -> List[IndicatorPoint]:
    """
    Causal Wilder's RSI:
    - First avg_gain / avg_loss computed as SMA over first `period` price changes.
    - Subsequent steps use Wilder smoothing: (prev_avg * (period - 1) + current) / period.
    """
    if period < 2:
        raise ValueError("RSI period must be >= 2")
    n = len(candles)
    out: List[IndicatorPoint] = [IndicatorPoint(timestamp=c.timestamp, value=None) for c in candles]
    if n <= period:
        return out

    gains: List[float] = []
    losses: List[float] = []
    for i in range(1, period + 1):
        delta = candles[i].close - candles[i - 1].close
        gains.append(max(delta, 0.0))
        losses.append(max(-delta, 0.0))

    avg_gain = sum(gains) / float(period)
    avg_loss = sum(losses) / float(period)

    def _rsi(ag: float, al: float) -> float:
        if al == 0.0:
            return 100.0 if ag > 0.0 else 50.0
        rs = ag / al
        return round(100.0 - (100.0 / (1.0 + rs)), 4)

    out[period] = IndicatorPoint(timestamp=candles[period].timestamp, value=_rsi(avg_gain, avg_loss))
    for i in range(period + 1, n):
        delta = candles[i].close - candles[i - 1].close
        gain = max(delta, 0.0)
        loss = max(-delta, 0.0)
        avg_gain = (avg_gain * (period - 1) + gain) / float(period)
        avg_loss = (avg_loss * (period - 1) + loss) / float(period)
        out[i] = IndicatorPoint(timestamp=candles[i].timestamp, value=_rsi(avg_gain, avg_loss))

    return out


def detect_rsi_divergences(
    candles: List[NormalizedCandle],
    rsi_series: List[IndicatorPoint],
    pivot_lookback: int = 2,
) -> List[DivergenceEvent]:
    """
    Detect non-repainting bullish/bearish RSI divergences using strictly confirmed
    pivot highs/lows (pivot bar confirmed only after `pivot_lookback` closed right bars).
    """
    n = len(candles)
    if n < pivot_lookback * 2 + 5:
        return []

    pivot_lows: List[tuple[int, float, float]] = []
    pivot_highs: List[tuple[int, float, float]] = []

    for i in range(pivot_lookback, n - pivot_lookback):
        rsi_val = rsi_series[i].value
        if rsi_val is None:
            continue
        low_i = candles[i].low
        high_i = candles[i].high
        is_low = all(low_i < candles[i - j].low for j in range(1, pivot_lookback + 1)) and all(
            low_i <= candles[i + j].low for j in range(1, pivot_lookback + 1)
        )
        is_high = all(high_i > candles[i - j].high for j in range(1, pivot_lookback + 1)) and all(
            high_i >= candles[i + j].high for j in range(1, pivot_lookback + 1)
        )
        if is_low:
            pivot_lows.append((i, low_i, rsi_val))
        if is_high:
            pivot_highs.append((i, high_i, rsi_val))

    events: List[DivergenceEvent] = []
    for (i1, p1, r1), (i2, p2, r2) in zip(pivot_lows, pivot_lows[1:]):
        if p2 < p1 and r2 > r1:
            events.append(
                DivergenceEvent(
                    kind="BULLISH_DIVERGENCE",
                    timestamp=candles[i2].timestamp,
                    price=p2,
                    rsi=r2,
                    prior_timestamp=candles[i1].timestamp,
                    prior_price=p1,
                    prior_rsi=r1,
                )
            )
    for (i1, p1, r1), (i2, p2, r2) in zip(pivot_highs, pivot_highs[1:]):
        if p2 > p1 and r2 < r1:
            events.append(
                DivergenceEvent(
                    kind="BEARISH_DIVERGENCE",
                    timestamp=candles[i2].timestamp,
                    price=p2,
                    rsi=r2,
                    prior_timestamp=candles[i1].timestamp,
                    prior_price=p1,
                    prior_rsi=r1,
                )
            )
    events.sort(key=lambda e: e.timestamp)
    return events


def analyze_volume(
    candles: List[NormalizedCandle],
    avg_window: int = 20,
    spike_threshold: float = 1.8,
    breakout_lookback: int = 20,
    volume_is_proxy: bool = False,
    volume_source_note: Optional[str] = None,
) -> VolumeSummary:
    """Analyze traded volume, relative volume, spikes, and breakout confirmation."""
    if not candles:
        return VolumeSummary(volume_is_proxy=volume_is_proxy, note="No candle data available.")

    all_zero = all(c.volume <= 0 for c in candles)
    if all_zero:
        return VolumeSummary(
            volume_is_proxy=volume_is_proxy,
            note=volume_source_note or "Direct traded volume is unavailable for this index spot feed.",
        )

    curr = candles[-1]
    lookback = candles[max(0, len(candles) - avg_window - 1) : -1]
    if not lookback:
        lookback = candles
    avg_vol = sum(c.volume for c in lookback) / float(len(lookback)) if lookback else 0.0
    rvol = round(curr.volume / avg_vol, 2) if avg_vol > 0 else None
    spike = bool(rvol is not None and rvol >= spike_threshold)

    if rvol is None:
        strength: Literal["STRONG", "AVERAGE", "WEAK", "UNAVAILABLE"] = "UNAVAILABLE"
    elif rvol >= 1.5:
        strength = "STRONG"
    elif rvol <= 0.75:
        strength = "WEAK"
    else:
        strength = "AVERAGE"

    breakout_status: Literal[
        "BREAKOUT_CONFIRMED",
        "BREAKDOWN_CONFIRMED",
        "LOW_VOLUME_BREAKOUT_WARNING",
        "NONE",
        "UNAVAILABLE",
    ] = "NONE"

    prior_window = candles[max(0, len(candles) - breakout_lookback - 1) : -1]
    if prior_window and rvol is not None:
        prior_high = max(c.high for c in prior_window)
        prior_low = min(c.low for c in prior_window)
        if curr.close > prior_high:
            breakout_status = "BREAKOUT_CONFIRMED" if rvol >= 1.3 else "LOW_VOLUME_BREAKOUT_WARNING"
        elif curr.close < prior_low:
            breakout_status = "BREAKDOWN_CONFIRMED" if rvol >= 1.3 else "LOW_VOLUME_BREAKOUT_WARNING"

    note = volume_source_note or (
        "Proxy/futures volume used." if volume_is_proxy else "Actual traded exchange volume."
    )
    return VolumeSummary(
        current_volume=round(curr.volume, 2),
        average_volume=round(avg_vol, 2),
        relative_volume=rvol,
        is_volume_spike=spike,
        strength=strength,
        breakout_status=breakout_status,
        volume_is_proxy=volume_is_proxy,
        note=note,
    )


def compute_all_indicators(
    candles: List[NormalizedCandle],
    ema_fast_period: int = 9,
    ema_mid_period: int = 15,
    ema_trend_period: int = 200,
    rsi_period: int = 14,
    rsi_overbought: float = 70.0,
    rsi_oversold: float = 30.0,
    volume_is_proxy: bool = False,
    volume_source_note: Optional[str] = None,
) -> TechnicalIndicatorsOutput:
    """Compute EMA, RSI (+ divergences), and Volume analysis over normalized candles."""
    ema_fast = compute_ema_series(candles, ema_fast_period)
    ema_mid = compute_ema_series(candles, ema_mid_period)
    ema_trend = compute_ema_series(candles, ema_trend_period)
    rsi = compute_rsi_series(candles, rsi_period)

    last_close = candles[-1].close if candles else None
    ef = ema_fast[-1].value if ema_fast else None
    em = ema_mid[-1].value if ema_mid else None
    et = ema_trend[-1].value if ema_trend else None

    if ef is not None and em is not None:
        short_mom: Literal["BULLISH", "BEARISH", "NEUTRAL", "UNAVAILABLE"] = (
            "BULLISH" if ef > em else "BEARISH" if ef < em else "NEUTRAL"
        )
    else:
        short_mom = "UNAVAILABLE"

    if last_close is not None and et is not None:
        long_trend: Literal["BULLISH", "BEARISH", "NEUTRAL", "UNAVAILABLE"] = (
            "BULLISH" if last_close > et else "BEARISH" if last_close < et else "NEUTRAL"
        )
    else:
        long_trend = "UNAVAILABLE"

    if short_mom == "BULLISH" and long_trend in ("BULLISH", "UNAVAILABLE"):
        ema_label: Literal["BULLISH", "BEARISH", "MIXED", "UNAVAILABLE"] = "BULLISH"
    elif short_mom == "BEARISH" and long_trend in ("BEARISH", "UNAVAILABLE"):
        ema_label = "BEARISH"
    elif short_mom == "UNAVAILABLE" and long_trend == "UNAVAILABLE":
        ema_label = "UNAVAILABLE"
    else:
        ema_label = "MIXED"

    last_rsi = rsi[-1].value if rsi else None
    if last_rsi is None:
        rsi_mom: Literal["BULLISH", "BEARISH", "NEUTRAL", "UNAVAILABLE"] = "UNAVAILABLE"
        rsi_zone: Literal["OVERBOUGHT", "OVERSOLD", "NEUTRAL", "UNAVAILABLE"] = "UNAVAILABLE"
    else:
        rsi_mom = "BULLISH" if last_rsi > 50.0 else "BEARISH" if last_rsi < 50.0 else "NEUTRAL"
        rsi_zone = (
            "OVERBOUGHT"
            if last_rsi >= rsi_overbought
            else "OVERSOLD"
            if last_rsi <= rsi_oversold
            else "NEUTRAL"
        )

    divs = detect_rsi_divergences(candles, rsi)
    vol_summary = analyze_volume(
        candles,
        volume_is_proxy=volume_is_proxy,
        volume_source_note=volume_source_note,
    )

    return TechnicalIndicatorsOutput(
        ema_fast=ema_fast,
        ema_mid=ema_mid,
        ema_trend=ema_trend,
        rsi=rsi,
        ema_summary=EmaSummary(
            ema_fast_period=ema_fast_period,
            ema_mid_period=ema_mid_period,
            ema_trend_period=ema_trend_period,
            ema_fast_current=ef,
            ema_mid_current=em,
            ema_trend_current=et,
            short_term_momentum=short_mom,
            long_term_trend=long_trend,
            ema_trend_label=ema_label,
        ),
        rsi_summary=RsiSummary(
            period=rsi_period,
            overbought_level=rsi_overbought,
            oversold_level=rsi_oversold,
            current=last_rsi,
            momentum=rsi_mom,
            zone=rsi_zone,
            divergences=divs,
        ),
        volume_summary=vol_summary,
    )
