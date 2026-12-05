"""Tests for candle deduplication, timestamp synchronization, gap detection, and freshness."""

from datetime import datetime, timedelta, timezone

from app.market_data.schemas import DataStatus, MarketSessionStatus, NormalizedCandle, Timeframe
from app.market_data.validation import (
    align_timestamp,
    classify_freshness,
    compute_direction,
    validate_and_normalize_candles,
)


def test_align_timestamp_to_5m_boundary() -> None:
    ts = 1700000123
    aligned = align_timestamp(ts, Timeframe.M5)
    assert aligned % 300 == 0
    assert aligned <= ts


def test_deduplicate_sort_and_reject_invalid_candles() -> None:
    base = 1700000100  # aligned to 300s? 1700000100 % 300 == 0
    candles = [
        NormalizedCandle(timestamp=base + 300, open=102, high=105, low=101, close=104, volume=500),
        # Duplicate on first bucket (later entry overwrites)
        NormalizedCandle(timestamp=base + 15, open=100, high=103, low=99, close=102, volume=200),
        NormalizedCandle(timestamp=base + 45, open=100, high=103, low=99, close=102.5, volume=350),
        # Invalid OHLC (high < open)
        NormalizedCandle(timestamp=base + 600, open=105, high=101, low=100, close=102, volume=100),
        # Valid candle leaving a 1-bar gap at base + 600
        NormalizedCandle(timestamp=base + 900, open=104, high=106, low=103, close=105, volume=400),
    ]

    cleaned, warnings = validate_and_normalize_candles(candles, Timeframe.M5)
    assert len(cleaned) == 3
    assert cleaned[0].close == 102.5
    assert [c.timestamp for c in cleaned] == [base, base + 300, base + 900]
    assert any("duplicate" in w.lower() for w in warnings)
    assert any("invalid" in w.lower() for w in warnings)
    assert any("missing" in w.lower() for w in warnings)


def test_classify_freshness_honesty() -> None:
    now = datetime(2026, 12, 4, 6, 0, tzinfo=timezone.utc)

    # Simulated always returns DEMO DATA
    st, _ = classify_freshness(now, MarketSessionStatus.LIVE, is_simulated=True, now_utc=now)
    assert st == DataStatus.DEMO_DATA

    # Missing timestamp during live session -> DATA UNAVAILABLE
    st, _ = classify_freshness(None, MarketSessionStatus.LIVE, is_simulated=False, now_utc=now)
    assert st == DataStatus.DATA_UNAVAILABLE

    # Closed exchange -> MARKET CLOSED
    st, _ = classify_freshness(now - timedelta(hours=10), MarketSessionStatus.CLOSED, now_utc=now)
    assert st == DataStatus.MARKET_CLOSED

    # Stale timestamp during live session -> DELAYED DATA
    st, delay = classify_freshness(now - timedelta(minutes=5), MarketSessionStatus.LIVE, now_utc=now)
    assert st == DataStatus.DELAYED_DATA
    assert delay == 300

    # Fresh timestamp during live session -> LIVE DATA
    st, delay = classify_freshness(now - timedelta(seconds=3), MarketSessionStatus.LIVE, now_utc=now)
    assert st == DataStatus.LIVE_DATA
    assert delay == 3


def test_compute_direction() -> None:
    assert compute_direction(101.0, 100.0) == "BULLISH"
    assert compute_direction(99.0, 100.0) == "BEARISH"
    assert compute_direction(100.01, 100.0) == "NEUTRAL"
    assert compute_direction(None, 100.0) == "UNKNOWN"
