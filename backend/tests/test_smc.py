"""Tests for Phase 6 non-repainting SMC Engine & Combined Analysis Panel."""

from fastapi.testclient import TestClient

from app.analysis.smc import SmcConfig, compute_smc_analysis
from app.main import create_app
from app.market_data.schemas import NormalizedCandle


def _bar(idx: int, o: float, h: float, l: float, c: float, vol: float = 1000.0) -> NormalizedCandle:
    return NormalizedCandle(
        timestamp=1700000100 + idx * 300,
        open=o,
        high=h,
        low=l,
        close=c,
        volume=vol,
    )


def test_wick_crossing_does_not_confirm_bos_and_close_confirms() -> None:
    # Build swing high at idx 2 (high=110) confirmed at idx 4
    bars = [
        _bar(0, 100, 104, 99, 103),
        _bar(1, 103, 107, 102, 106),
        _bar(2, 106, 110, 105, 108),  # Pivot high 110
        _bar(3, 108, 108, 103, 104),
        _bar(4, 104, 106, 101, 102),  # Confirms swing high 110 at bar 4
        # Bar 5: wick pierces 110 (high=112) but closes at 109 -> MUST NOT confirm BOS
        _bar(5, 102, 112, 102, 109),
    ]
    smc_wick = compute_smc_analysis(bars, SmcConfig(swing_left=2, swing_right=2))
    assert len(smc_wick.bos_events) == 0

    # Bar 6: bearish candle before impulse, then Bar 7 closes at 114 > 110 -> confirms BULLISH BOS
    bars.append(_bar(6, 109, 109.5, 106, 107))  # Bearish OB candle
    bars.append(_bar(7, 107, 115, 107, 114))
    smc_close = compute_smc_analysis(bars, SmcConfig(swing_left=2, swing_right=2))
    assert len(smc_close.bos_events) == 1
    assert smc_close.bos_events[0].direction == "BULLISH"
    assert smc_close.bos_events[0].status == "CONFIRMED"
    assert smc_close.bos_events[0].broken_level == 110.0
    assert smc_close.market_structure == "BULLISH"
    assert len(smc_close.order_blocks) == 1
    assert smc_close.order_blocks[0].direction == "BULLISH"
    assert smc_close.order_blocks[0].status == "FRESH"


def test_choch_potential_vs_confirmed_and_ob_mitigation() -> None:
    bars = [
        _bar(0, 100, 104, 99, 103),
        _bar(1, 103, 107, 102, 106),
        _bar(2, 106, 110, 105, 108),   # Swing High 110
        _bar(3, 108, 108, 104, 105),
        _bar(4, 105, 106, 103, 104),   # Swing High 110 confirmed
        _bar(5, 104, 105, 101, 102),
        _bar(6, 102, 103, 98, 99),     # Swing Low 98
        _bar(7, 99, 104, 99, 103),
        _bar(8, 103, 106, 102, 105),   # Swing Low 98 confirmed
        _bar(9, 105, 108, 104, 106),   # Bearish OB anchor? Wait: bullish close 106 > 105
        _bar(10, 106, 107, 103, 104),  # Bearish candle (OB: high=107, low=103)
        _bar(11, 104, 113, 104, 112),  # Bullish BOS > 110 -> bias becomes BULLISH, OB [103, 107] created
        # Bar 12: wick dips to 97 < 98, closes at 99 -> POTENTIAL Bearish CHoCH (not confirmed)
        _bar(12, 112, 112, 97, 99),
    ]
    smc = compute_smc_analysis(bars, SmcConfig(swing_left=2, swing_right=2))
    assert any(c.event_type == "CHoCH" and c.status == "POTENTIAL" and c.direction == "BEARISH" for c in smc.choch_events)
    assert smc.market_structure == "BULLISH"
    # Bar 12 low 97 <= OB high 107 -> Bullish OB mitigated
    assert smc.order_blocks[0].status == "MITIGATED"

    # Bar 13 closes below 98 -> CONFIRMED Bearish CHoCH
    bars.append(_bar(13, 99, 100, 95, 96))
    smc2 = compute_smc_analysis(bars, SmcConfig(swing_left=2, swing_right=2))
    assert any(c.event_type == "CHoCH" and c.status == "CONFIRMED" and c.direction == "BEARISH" for c in smc2.choch_events)
    assert smc2.market_structure == "BEARISH"


def test_fvg_progression_and_premium_discount() -> None:
    bars = [
        _bar(0, 100, 102, 99, 101),    # c0 high = 102
        _bar(1, 101, 109, 101, 108),   # Strong impulse
        _bar(2, 108, 112, 106, 111),   # c2 low = 106 > 102 -> Bullish FVG [102, 106] FRESH
        _bar(3, 111, 111, 104, 105),   # Dips to 104 -> PARTIALLY_FILLED (50%)
        _bar(4, 105, 106, 101, 102),   # Dips to 101 <= 102 -> FILLED (100%)
        _bar(5, 102, 104, 100, 103),   # Swing Low 100
        _bar(6, 103, 105, 102, 104),   # Confirms Swing Low 100
    ]
    # Check partial fill at bar 3
    smc_partial = compute_smc_analysis(bars[:4], SmcConfig(swing_left=1, swing_right=1))
    assert len(smc_partial.fvgs) == 1
    assert smc_partial.fvgs[0].status == "PARTIALLY_FILLED"
    assert smc_partial.fvgs[0].fill_percent == 50.0

    # Check full fill at bar 4
    smc_full = compute_smc_analysis(bars, SmcConfig(swing_left=1, swing_right=1))
    assert smc_full.fvgs[0].status == "FILLED"
    assert smc_full.fvgs[0].fill_percent == 100.0
    assert smc_full.premium_discount is not None
    assert smc_full.premium_discount.equilibrium == round(
        (smc_full.premium_discount.range_high + smc_full.premium_discount.range_low) / 2.0, 2
    )


def test_smc_non_repainting_causality() -> None:
    bars = [
        _bar(0, 100, 103, 99, 102),
        _bar(1, 102, 106, 101, 105),
        _bar(2, 105, 109, 104, 107),
        _bar(3, 107, 107, 102, 103),
        _bar(4, 103, 105, 100, 101),
        _bar(5, 101, 104, 98, 99),
        _bar(6, 99, 102, 97, 101),
        _bar(7, 101, 108, 101, 107),
        _bar(8, 107, 112, 106, 111),
        _bar(9, 111, 115, 110, 114),
    ]
    cutoff = 6
    smc_prefix = compute_smc_analysis(bars[:cutoff], SmcConfig(swing_left=2, swing_right=2))
    smc_full = compute_smc_analysis(bars, SmcConfig(swing_left=2, swing_right=2))

    prefix_cutoff_ts = bars[cutoff - 1].timestamp
    full_swings_up_to_cutoff = [s for s in smc_full.swings if s.confirmed_at_timestamp <= prefix_cutoff_ts]
    assert [(s.timestamp, s.price, s.kind) for s in smc_prefix.swings] == [
        (s.timestamp, s.price, s.kind) for s in full_swings_up_to_cutoff
    ]
    full_bos_up_to_cutoff = [b for b in smc_full.bos_events if b.timestamp <= prefix_cutoff_ts]
    assert smc_prefix.bos_events == full_bos_up_to_cutoff


def test_combined_smc_technical_endpoint() -> None:
    app = create_app()
    bars = [
        _bar(i, 100 + i * 0.6, 102 + i * 0.6, 99 + i * 0.6, 101 + i * 0.6).model_dump()
        for i in range(25)
    ]
    with TestClient(app) as client:
        resp = client.post(
            "/api/analysis/chart/compute",
            json={"symbol": "NIFTY 50", "exchange": "NSE", "timeframe": "5m", "candles": bars, "is_simulated": True},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["smc"] is not None
        assert data["combined_analysis"] is not None
        assert data["combined_analysis"]["final_analysis"] in {
            "STRONG BULLISH", "BULLISH", "NEUTRAL", "BEARISH", "STRONG BEARISH"
        }
        assert len(data["combined_analysis"]["explanation_points"]) >= 1
