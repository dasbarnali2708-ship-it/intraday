"""Market data validation: deduplication, OHLC sanity, gap checks, and freshness."""

from datetime import datetime, timezone
from typing import List, Literal, Optional, Tuple

from app.market_data.schemas import (
    DataStatus,
    MarketSessionStatus,
    NormalizedCandle,
    Timeframe,
)


def align_timestamp(epoch_seconds: int, timeframe: Timeframe) -> int:
    """Snap a UTC epoch-second timestamp down to its timeframe bucket boundary."""
    step = timeframe.seconds
    return (int(epoch_seconds) // step) * step


def validate_and_normalize_candles(
    candles: List[NormalizedCandle],
    timeframe: Timeframe,
    align_timestamps: bool = True,
) -> Tuple[List[NormalizedCandle], List[str]]:
    """
    Validate, deduplicate, and chronologically sort OHLCV candles.

    - Prevents duplicate candles (keeps the latest record per bucket timestamp).
    - Rejects corrupted OHLC rows (non-positive prices, high < low, negative volume).
    - Detects missing intraday/historical bar gaps without inventing synthetic bars.
    """
    warnings: List[str] = []
    deduped: dict[int, NormalizedCandle] = {}
    duplicate_count = 0
    invalid_count = 0

    for bar in candles:
        if (
            bar.open <= 0
            or bar.high <= 0
            or bar.low <= 0
            or bar.close <= 0
            or bar.high < max(bar.open, bar.close, bar.low)
            or bar.low > min(bar.open, bar.close, bar.high)
            or bar.volume < 0
        ):
            invalid_count += 1
            continue

        ts = align_timestamp(bar.timestamp, timeframe) if align_timestamps else int(bar.timestamp)
        if ts in deduped:
            duplicate_count += 1
        deduped[ts] = NormalizedCandle(
            timestamp=ts,
            open=bar.open,
            high=bar.high,
            low=bar.low,
            close=bar.close,
            volume=bar.volume,
            is_closed=bar.is_closed,
        )

    if duplicate_count:
        warnings.append(f"Removed {duplicate_count} duplicate candle(s) on {timeframe.value} boundary.")
    if invalid_count:
        warnings.append(f"Dropped {invalid_count} invalid OHLCV candle(s).")

    ordered = [deduped[k] for k in sorted(deduped.keys())]

    # Detect intraday continuity gaps within same UTC day for intraday timeframes
    step = timeframe.seconds
    if timeframe != Timeframe.D1 and len(ordered) > 1:
        gap_count = 0
        for prev, curr in zip(ordered, ordered[1:]):
            diff = curr.timestamp - prev.timestamp
            # Only flag gaps strictly inside a plausible continuous session (< 4 hours)
            if step < diff < 4 * 3600:
                gap_count += (diff // step) - 1
        if gap_count > 0:
            warnings.append(f"Detected {gap_count} missing intraday bar(s) in {timeframe.value} series.")

    return ordered, warnings


def classify_freshness(
    last_timestamp: Optional[datetime],
    session_status: MarketSessionStatus,
    is_simulated: bool = False,
    provider_delay_seconds: Optional[int] = None,
    stale_threshold_seconds: int = 120,
    now_utc: Optional[datetime] = None,
) -> Tuple[DataStatus, Optional[int]]:
    """Classify quote/series status honestly using timestamp age and session state."""
    if is_simulated:
        return DataStatus.DEMO_DATA, provider_delay_seconds

    if last_timestamp is None:
        if session_status in (MarketSessionStatus.CLOSED, MarketSessionStatus.HOLIDAY):
            return DataStatus.MARKET_CLOSED, None
        return DataStatus.DATA_UNAVAILABLE, None

    now = now_utc or datetime.now(timezone.utc)
    ts = last_timestamp if last_timestamp.tzinfo else last_timestamp.replace(tzinfo=timezone.utc)
    age_seconds = max(0, int((now - ts).total_seconds()))
    effective_delay = max(age_seconds, provider_delay_seconds or 0)

    if session_status in (MarketSessionStatus.CLOSED, MarketSessionStatus.HOLIDAY, MarketSessionStatus.POST_CLOSE):
        return DataStatus.MARKET_CLOSED, effective_delay

    if effective_delay > stale_threshold_seconds or (provider_delay_seconds or 0) > 15:
        return DataStatus.DELAYED_DATA, effective_delay

    return DataStatus.LIVE_DATA, effective_delay


def compute_direction(last_price: Optional[float], previous_close: Optional[float]) -> Literal["BULLISH", "BEARISH", "NEUTRAL", "UNKNOWN"]:
    """Derive directional label from price vs previous close."""
    if last_price is None or previous_close is None or previous_close == 0:
        return "UNKNOWN"
    pct = ((last_price - previous_close) / previous_close) * 100.0
    if pct > 0.05:
        return "BULLISH"
    if pct < -0.05:
        return "BEARISH"
    return "NEUTRAL"
