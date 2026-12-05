"""Automatic Support & Resistance detection with level merging and floor pivots (Section 10)."""

from datetime import datetime, timezone
from typing import List, Literal, Optional
from zoneinfo import ZoneInfo

from pydantic import BaseModel, Field

from app.market_data.schemas import NormalizedCandle

IST = ZoneInfo("Asia/Kolkata")


class PriceLevel(BaseModel):
    """Merged support, resistance, previous-day, or pivot level."""

    price: float
    zone_low: float
    zone_high: float
    kind: Literal["SUPPORT", "RESISTANCE", "PDH", "PDL", "PDC", "PIVOT"]
    strength: Literal["MAJOR", "MINOR"]
    touch_count: int = 1
    label: str


class PivotPoints(BaseModel):
    """Classic floor pivot points calculated from prior completed session."""

    pivot: float
    r1: float
    r2: float
    s1: float
    s2: float


class SupportResistanceOutput(BaseModel):
    levels: List[PriceLevel] = Field(default_factory=list)
    pdh: Optional[float] = None
    pdl: Optional[float] = None
    pdc: Optional[float] = None
    pivots: Optional[PivotPoints] = None
    nearest_support: Optional[float] = None
    nearest_resistance: Optional[float] = None


def _merge_levels(
    raw_points: List[tuple[float, Literal["SUPPORT", "RESISTANCE"]]],
    tolerance_pct: float = 0.002,
    major_min_touches: int = 2,
) -> List[PriceLevel]:
    """Cluster nearby price levels within tolerance_pct to prevent chart clutter."""
    if not raw_points:
        return []

    sorted_pts = sorted(raw_points, key=lambda item: item[0])
    clusters: List[List[tuple[float, Literal["SUPPORT", "RESISTANCE"]]]] = [[sorted_pts[0]]]

    for price, kind in sorted_pts[1:]:
        last_cluster = clusters[-1]
        cluster_avg = sum(p for p, _ in last_cluster) / len(last_cluster)
        if abs(price - cluster_avg) / max(cluster_avg, 1e-9) <= tolerance_pct and last_cluster[0][1] == kind:
            last_cluster.append((price, kind))
        else:
            clusters.append([(price, kind)])

    merged: List[PriceLevel] = []
    for cluster in clusters:
        prices = [p for p, _ in cluster]
        kind = cluster[0][1]
        touches = len(cluster)
        avg_price = round(sum(prices) / touches, 2)
        strength: Literal["MAJOR", "MINOR"] = "MAJOR" if touches >= major_min_touches else "MINOR"
        label = f"{'Major' if strength == 'MAJOR' else 'Minor'} {'Sup' if kind == 'SUPPORT' else 'Res'} ({touches}T)"
        merged.append(
            PriceLevel(
                price=avg_price,
                zone_low=round(min(prices), 2),
                zone_high=round(max(prices), 2),
                kind=kind,
                strength=strength,
                touch_count=touches,
                label=label,
            )
        )
    return merged


def compute_support_resistance(
    candles: List[NormalizedCandle],
    pivot_lookback: int = 2,
    tolerance_pct: float = 0.002,
) -> SupportResistanceOutput:
    """Detect swing S/R zones, merge overlaps, and compute PDH/PDL/PDC + Floor Pivots."""
    if not candles:
        return SupportResistanceOutput()

    # 1. Previous trading day levels (using IST calendar date grouping)
    by_day: dict[str, List[NormalizedCandle]] = {}
    for bar in candles:
        day_key = datetime.fromtimestamp(bar.timestamp, tz=timezone.utc).astimezone(IST).date().isoformat()
        by_day.setdefault(day_key, []).append(bar)

    sorted_days = sorted(by_day.keys())
    pdh = pdl = pdc = None
    pivots: Optional[PivotPoints] = None
    if len(sorted_days) >= 2:
        prev_day_bars = by_day[sorted_days[-2]]
        pdh = round(max(b.high for b in prev_day_bars), 2)
        pdl = round(min(b.low for b in prev_day_bars), 2)
        pdc = round(prev_day_bars[-1].close, 2)
        p = round((pdh + pdl + pdc) / 3.0, 2)
        pivots = PivotPoints(
            pivot=p,
            r1=round(2.0 * p - pdl, 2),
            r2=round(p + (pdh - pdl), 2),
            s1=round(2.0 * p - pdh, 2),
            s2=round(p - (pdh - pdl), 2),
        )

    # 2. Swing highs/lows from strictly closed bars
    raw_pts: List[tuple[float, Literal["SUPPORT", "RESISTANCE"]]] = []
    n = len(candles)
    for i in range(pivot_lookback, n - pivot_lookback):
        h = candles[i].high
        l = candles[i].low
        if all(h > candles[i - j].high for j in range(1, pivot_lookback + 1)) and all(
            h >= candles[i + j].high for j in range(1, pivot_lookback + 1)
        ):
            raw_pts.append((h, "RESISTANCE"))
        if all(l < candles[i - j].low for j in range(1, pivot_lookback + 1)) and all(
            l <= candles[i + j].low for j in range(1, pivot_lookback + 1)
        ):
            raw_pts.append((l, "SUPPORT"))

    # Count re-touches on candle highs/lows against swing zones
    merged = _merge_levels(raw_pts, tolerance_pct=tolerance_pct, major_min_touches=2)
    for lvl in merged:
        band = lvl.price * tolerance_pct
        touches = sum(
            1
            for bar in candles
            if (lvl.kind == "RESISTANCE" and abs(bar.high - lvl.price) <= band)
            or (lvl.kind == "SUPPORT" and abs(bar.low - lvl.price) <= band)
        )
        lvl.touch_count = max(lvl.touch_count, touches)
        lvl.strength = "MAJOR" if lvl.touch_count >= 2 else "MINOR"
        lvl.label = f"{'Major' if lvl.strength == 'MAJOR' else 'Minor'} {'Sup' if lvl.kind == 'SUPPORT' else 'Res'} ({lvl.touch_count}T)"

    last_close = candles[-1].close
    supports = [l.price for l in merged if l.kind == "SUPPORT" and l.price <= last_close]
    resistances = [l.price for l in merged if l.kind == "RESISTANCE" and l.price >= last_close]
    if pdl is not None and pdl <= last_close:
        supports.append(pdl)
    if pdh is not None and pdh >= last_close:
        resistances.append(pdh)

    nearest_sup = round(max(supports), 2) if supports else None
    nearest_res = round(min(resistances), 2) if resistances else None

    return SupportResistanceOutput(
        levels=merged,
        pdh=pdh,
        pdl=pdl,
        pdc=pdc,
        pivots=pivots,
        nearest_support=nearest_sup,
        nearest_resistance=nearest_res,
    )
