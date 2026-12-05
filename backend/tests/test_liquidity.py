"""Tests for Phase 7 causal Liquidity Sweep Engine (Section 9)."""

from datetime import datetime, timezone

from fastapi.testclient import TestClient

from app.analysis.liquidity import LiquidityConfig, compute_liquidity_analysis
from app.analysis.smc import SmcConfig, compute_smc_analysis
from app.analysis.support_resistance import compute_support_resistance
from app.main import create_app
from app.market_data.schemas import NormalizedCandle, Timeframe


def _bar(idx: int, o: float, h: float, l: float, c: float, vol: float = 1000.0, start_ts: int = 1700000100) -> NormalizedCandle:
    return NormalizedCandle(
        timestamp=start_ts + idx * 300,
        open=o,
        high=h,
        low=l,
        close=c,
        volume=vol,
    )


def test_confirmed_bsl_sweep_vs_breakout_failed_sweep() -> None:
    # Swing high at idx 2 (110.0) confirmed at idx 4
    bars = [
        _bar(0, 100, 104, 99, 103),
        _bar(1, 103, 107, 102, 106),
        _bar(2, 106, 110, 105, 108),  # Swing high 110
        _bar(3, 108, 108, 103, 104),
        _bar(4, 104, 106, 101, 102),  # Confirms swing high 110
        # Bar 5: Sweeps above 110 to 113.5, rejects sharply and closes at 107.5
        # Upper wick = 113.5 - 107.5 = 6.0; range = 113.5 - 102 = 11.5 -> rejection_ratio = 0.52 >= 0.35
        _bar(5, 102, 113.5, 102, 107.5, vol=1600.0),
    ]
    smc = compute_smc_analysis(bars, SmcConfig(swing_left=2, swing_right=2))
    liq = compute_liquidity_analysis(bars, smc, symbol="NIFTY 50", timeframe=Timeframe.M5)
    assert len(liq.sweeps) == 1
    sw = liq.sweeps[0]
    assert sw.sweep_type == "BSL_SWEEP"
    assert sw.label == "BSL SWEEP"
    assert sw.confirmation_status == "CONFIRMED"
    assert sw.wick_penetration == 3.5
    assert sw.direction == "BEARISH"
    assert any(a.alert_type == "BSL_SWEEP" for a in liq.alerts)

    # Now test breakout (closes above 110 -> FAILED sweep, NOT confirmed)
    bars_breakout = bars[:5] + [_bar(5, 102, 114, 102, 113.5, vol=1600.0)]
    smc_b = compute_smc_analysis(bars_breakout, SmcConfig(swing_left=2, swing_right=2))
    liq_b = compute_liquidity_analysis(bars_breakout, smc_b, symbol="NIFTY 50", timeframe=Timeframe.M5)
    assert len(liq_b.sweeps) == 1
    assert liq_b.sweeps[0].confirmation_status == "FAILED"
    assert liq_b.latest_confirmed_sweep is None


def test_confirmed_ssl_sweep() -> None:
    bars = [
        _bar(0, 110, 111, 106, 107),
        _bar(1, 107, 108, 103, 104),
        _bar(2, 104, 105, 100, 102),  # Swing low 100
        _bar(3, 102, 106, 102, 105),
        _bar(4, 105, 108, 104, 107),  # Confirms swing low 100
        # Bar 5: Sweeps below 100 to 96.5 and reclaims to close at 103
        _bar(5, 107, 107, 96.5, 103.0, vol=1500.0),
    ]
    smc = compute_smc_analysis(bars, SmcConfig(swing_left=2, swing_right=2))
    liq = compute_liquidity_analysis(bars, smc, symbol="BANK NIFTY", timeframe=Timeframe.M5)
    assert any(s.sweep_type == "SSL_SWEEP" and s.confirmation_status == "CONFIRMED" and s.direction == "BULLISH" for s in liq.sweeps)


def test_equal_highs_and_pdh_swept_alerts() -> None:
    day1 = int(datetime(2026, 12, 3, 4, 0, tzinfo=timezone.utc).timestamp())
    day2 = int(datetime(2026, 12, 4, 4, 0, tzinfo=timezone.utc).timestamp())
    bars = [
        _bar(0, 100, 105, 99, 104, start_ts=day1),
        _bar(1, 104, 110.0, 103, 106, start_ts=day1),  # PDH = 110.0, Swing high 110.0
        _bar(2, 106, 107, 101, 102, start_ts=day1),
        # Day 2
        _bar(0, 102, 106, 101, 105, start_ts=day2),
        _bar(1, 105, 110.05, 104, 106, start_ts=day2), # Second swing high ~110.0 -> EQH
        _bar(2, 106, 107, 102, 103, start_ts=day2),
        _bar(3, 103, 106, 102, 105, start_ts=day2),
        # Sweep PDH + EQH
        _bar(4, 105, 112.5, 105, 107.0, vol=2000.0, start_ts=day2),
    ]
    smc = compute_smc_analysis(bars, SmcConfig(swing_left=1, swing_right=1))
    sr = compute_support_resistance(bars, pivot_lookback=1)
    liq = compute_liquidity_analysis(bars, smc, sr=sr, symbol="RELIANCE", timeframe=Timeframe.M5)
    assert any(l.pool_type == "EQUAL_HIGHS" for l in liq.levels)
    assert any(l.pool_type == "PDH" for l in liq.levels)
    assert any(a.alert_type == "PDH_SWEPT" for a in liq.alerts)
    # Alert IDs are unique (no duplicates)
    alert_ids = [a.alert_id for a in liq.alerts]
    assert len(alert_ids) == len(set(alert_ids))


def test_liquidity_non_repainting_prefix_invariance() -> None:
    bars = [
        _bar(0, 100, 104, 99, 103),
        _bar(1, 103, 107, 102, 106),
        _bar(2, 106, 110, 105, 108),
        _bar(3, 108, 108, 103, 104),
        _bar(4, 104, 106, 101, 102),
        _bar(5, 102, 113.5, 102, 107.5, vol=1600.0),
        _bar(6, 107.5, 108, 103, 104),
        _bar(7, 104, 105, 100, 101),
    ]
    cutoff = 6
    cutoff_ts = bars[cutoff - 1].timestamp
    smc_pre = compute_smc_analysis(bars[:cutoff], SmcConfig(swing_left=2, swing_right=2))
    liq_pre = compute_liquidity_analysis(bars[:cutoff], smc_pre, symbol="TCS", timeframe=Timeframe.M5)

    smc_full = compute_smc_analysis(bars, SmcConfig(swing_left=2, swing_right=2))
    liq_full = compute_liquidity_analysis(bars, smc_full, symbol="TCS", timeframe=Timeframe.M5)

    full_sweeps_up_to_cutoff = [s for s in liq_full.sweeps if s.sweep_candle_timestamp <= cutoff_ts]
    assert liq_pre.sweeps == full_sweeps_up_to_cutoff


def test_chart_endpoint_includes_liquidity_output() -> None:
    app = create_app()
    bars = [
        _bar(0, 100, 104, 99, 103).model_dump(),
        _bar(1, 103, 107, 102, 106).model_dump(),
        _bar(2, 106, 110, 105, 108).model_dump(),
        _bar(3, 108, 108, 103, 104).model_dump(),
        _bar(4, 104, 106, 101, 102).model_dump(),
        _bar(5, 102, 113.5, 102, 107.5, vol=1600.0).model_dump(),
    ]
    with TestClient(app) as client:
        resp = client.post(
            "/api/analysis/chart/compute",
            json={"symbol": "SBIN", "exchange": "NSE", "timeframe": "5m", "candles": bars, "is_simulated": True},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["liquidity"] is not None
        assert data["liquidity"]["latest_confirmed_sweep"]["label"] == "BSL SWEEP"
        assert "BSL SWEEP" in data["combined_analysis"]["liquidity_summary"]
