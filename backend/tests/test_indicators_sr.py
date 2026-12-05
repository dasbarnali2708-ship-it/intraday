"""Reference-validated tests for EMA, Wilder RSI, Divergences, Volume, and Auto Support/Resistance."""

from datetime import datetime, timezone

from fastapi.testclient import TestClient

from app.analysis.indicators import (
    analyze_volume,
    compute_ema_series,
    compute_rsi_series,
    detect_rsi_divergences,
)
from app.analysis.support_resistance import compute_support_resistance
from app.main import create_app
from app.market_data.schemas import NormalizedCandle


def _bars_from_closes(closes: list[float], start_ts: int = 1700000100, step: int = 300) -> list[NormalizedCandle]:
    bars: list[NormalizedCandle] = []
    for idx, c in enumerate(closes):
        bars.append(
            NormalizedCandle(
                timestamp=start_ts + idx * step,
                open=c - 0.5,
                high=c + 1.0,
                low=c - 1.0,
                close=c,
                volume=1000.0 + idx * 10.0,
            )
        )
    return bars


def test_ema_matches_reference_and_is_causal() -> None:
    closes = [10.0, 12.0, 14.0, 16.0, 18.0]
    bars = _bars_from_closes(closes)
    ema3 = compute_ema_series(bars, period=3)

    # First 2 bars are None; bar[2] = SMA(10,12,14) = 12.0
    # k = 2/(3+1) = 0.5
    # bar[3] = 16*0.5 + 12*0.5 = 14.0
    # bar[4] = 18*0.5 + 14*0.5 = 16.0
    assert ema3[0].value is None
    assert ema3[1].value is None
    assert ema3[2].value == 12.0
    assert ema3[3].value == 14.0
    assert ema3[4].value == 16.0

    # Non-repainting: appending future bar does not change prior EMA values
    bars_extended = _bars_from_closes(closes + [50.0])
    ema3_ext = compute_ema_series(bars_extended, period=3)
    assert [p.value for p in ema3_ext[:5]] == [p.value for p in ema3]


def test_wilder_rsi_reference_calculation() -> None:
    # Classic Wilder 14-period RSI textbook reference closes
    closes = [
        44.34, 44.09, 44.15, 43.61, 44.33, 44.83, 45.10, 45.42, 45.84, 46.08,
        45.89, 46.03, 45.61, 46.28, 46.28, 46.00, 46.03, 46.41, 46.22, 45.64,
    ]
    bars = _bars_from_closes(closes)
    rsi = compute_rsi_series(bars, period=14)

    assert all(p.value is None for p in rsi[:14])
    # First Wilder RSI at index 14 is ~70.4641 (StockCharts / Wilder standard)
    assert rsi[14].value is not None
    assert abs(rsi[14].value - 70.4641) < 0.05
    # Index 19 is ~57.96
    assert rsi[19].value is not None
    assert abs(rsi[19].value - 57.96) < 0.15


def test_rsi_bullish_divergence_detection() -> None:
    # Construct lower price low with higher RSI low across two clear swing lows
    closes = [
        110, 108, 106, 104, 102, 100, 98, 96, 94, 92, 90, 88, 86, 84, 82,  # downtrend to RSI oversold
        80, 85, 89, 92, 90, 87, 84, 81, 79, 83, 87, 91, 95,  # second deeper price low (79 < 80) after bounce
    ]
    bars = _bars_from_closes([float(x) for x in closes])
    # Make bar[15] low=79.0 and bar[23] low=77.5 for crisp lower low
    bars[15].low = 79.0
    bars[23].low = 77.5
    rsi = compute_rsi_series(bars, period=14)
    divs = detect_rsi_divergences(bars, rsi, pivot_lookback=2)
    assert any(d.kind == "BULLISH_DIVERGENCE" for d in divs)


def test_volume_breakout_and_index_honesty() -> None:
    # Index with 0 volume -> honest unavailable note
    zero_vol_bars = [
        NormalizedCandle(timestamp=1700000100 + i * 300, open=100, high=101, low=99, close=100.5, volume=0.0)
        for i in range(25)
    ]
    v_zero = analyze_volume(zero_vol_bars)
    assert v_zero.current_volume is None
    assert "unavailable" in v_zero.note.lower()

    # Equity with strong breakout volume
    bars = [
        NormalizedCandle(timestamp=1700000100 + i * 300, open=100, high=102, low=99, close=101, volume=1000.0)
        for i in range(22)
    ]
    bars.append(
        NormalizedCandle(timestamp=1700000100 + 22 * 300, open=101, high=106, low=101, close=105, volume=2200.0)
    )
    v_break = analyze_volume(bars)
    assert v_break.is_volume_spike is True
    assert v_break.relative_volume == 2.2
    assert v_break.breakout_status == "BREAKOUT_CONFIRMED"

    # Low volume breakout warning
    bars[-1].volume = 700.0
    v_low = analyze_volume(bars)
    assert v_low.breakout_status == "LOW_VOLUME_BREAKOUT_WARNING"


def test_support_resistance_merging_and_pivots() -> None:
    # Day 1 (IST 2026-12-03): H=110, L=90, C=105 -> P=(110+90+105)/3 = 101.67
    day1_start = int(datetime(2026, 12, 3, 4, 0, tzinfo=timezone.utc).timestamp())
    day2_start = int(datetime(2026, 12, 4, 4, 0, tzinfo=timezone.utc).timestamp())

    bars = [
        NormalizedCandle(timestamp=day1_start, open=95, high=102, low=90, close=100, volume=1000),
        NormalizedCandle(timestamp=day1_start + 300, open=100, high=110, low=98, close=108, volume=1000),
        NormalizedCandle(timestamp=day1_start + 600, open=108, high=109, low=102, close=105, volume=1000),
        # Day 2 with repeated resistance near 110.0
        NormalizedCandle(timestamp=day2_start, open=105, high=107, low=103, close=106, volume=1000),
        NormalizedCandle(timestamp=day2_start + 300, open=106, high=110.05, low=105, close=107, volume=1000),
        NormalizedCandle(timestamp=day2_start + 600, open=107, high=108, low=102, close=103, volume=1000),
        NormalizedCandle(timestamp=day2_start + 900, open=103, high=106, low=101, close=105, volume=1000),
        NormalizedCandle(timestamp=day2_start + 1200, open=105, high=110.10, low=104, close=106, volume=1000),
        NormalizedCandle(timestamp=day2_start + 1500, open=106, high=107, low=103, close=104, volume=1000),
    ]
    sr = compute_support_resistance(bars, pivot_lookback=1, tolerance_pct=0.005)
    assert sr.pdh == 110.0
    assert sr.pdl == 90.0
    assert sr.pdc == 105.0
    assert sr.pivots is not None
    assert sr.pivots.pivot == 101.67
    res_levels = [l for l in sr.levels if l.kind == "RESISTANCE" and abs(l.price - 110.0) < 0.5]
    assert len(res_levels) == 1  # Overlapping ~110 touches merged into 1 zone
    assert res_levels[0].strength == "MAJOR"


def test_chart_analysis_and_settings_endpoints() -> None:
    app = create_app()
    with TestClient(app) as client:
        # Unconfigured symbol returns honest DATA UNAVAILABLE
        resp = client.get("/api/analysis/chart/NIFTY 50", params={"timeframe": "5m"})
        assert resp.status_code == 200
        assert resp.json()["status"] == "DATA UNAVAILABLE"

        # Compute on user-supplied candles
        bars = [b.model_dump() for b in _bars_from_closes([100.0 + i * 0.5 for i in range(30)])]
        comp_resp = client.post(
            "/api/analysis/chart/compute",
            json={"symbol": "RELIANCE", "exchange": "NSE", "timeframe": "5m", "candles": bars, "is_simulated": True},
        )
        assert comp_resp.status_code == 200
        comp = comp_resp.json()
        assert comp["status"] == "DEMO DATA"
        assert comp["indicators"]["ema_summary"]["ema_fast_current"] is not None
        assert comp["indicators"]["rsi_summary"]["current"] is not None

        # Persist chart settings
        prefs_resp = client.get("/api/settings/chart")
        assert prefs_resp.status_code == 200
        prefs = prefs_resp.json()
        prefs["show_ema_trend"] = False
        prefs["ema_fast_color"] = "#22d3ee"
        put_resp = client.put("/api/settings/chart", json=prefs)
        assert put_resp.status_code == 200
        assert put_resp.json()["show_ema_trend"] is False
        assert put_resp.json()["ema_fast_color"] == "#22d3ee"
