"""Tests for Phase 4 Market Direction Confirmation Engine & Pre-Market Briefing."""

from fastapi.testclient import TestClient

from app.main import create_app
from app.market_data.schemas import DataStatus, MarketRegion, MarketSessionStatus, NormalizedQuote
from app.market_direction.engine import (
    _eval_india_vix,
    compute_direction_report,
    default_direction_config,
)


def test_weight_normalization_when_factors_disabled() -> None:
    cfg = default_direction_config()
    # Disable global_markets (10), asian_markets (8), india_vix (6)
    for f in cfg.factors:
        if f.factor_id in {"global_markets", "asian_markets", "india_vix"}:
            f.enabled = False

    inputs = {
        "gift_nifty": (0.5, DataStatus.LIVE_DATA, "Gap up"),
        "nifty_50": (0.8, DataStatus.LIVE_DATA, "NIFTY up"),
        "sensex": (0.8, DataStatus.LIVE_DATA, "SENSEX up"),
        "market_breadth": (0.6, DataStatus.LIVE_DATA, "Positive breadth"),
        "intraday_price_action": (0.9, DataStatus.LIVE_DATA, "Strong momentum"),
        "smc_structure": (0.85, DataStatus.LIVE_DATA, "HH+HL"),
    }
    report = compute_direction_report(cfg, inputs)
    assert report.is_probability is False
    assert report.enabled_factor_count == 6
    assert report.available_factor_count == 6
    assert report.active_weight_coverage_pct == 100.0
    assert report.score is not None and report.score >= 75.0
    assert report.bias == "STRONG BULLISH"

    enabled_norm_sum = sum(f.normalized_weight_pct for f in report.factors if f.enabled)
    assert round(enabled_norm_sum, 1) == 100.0
    disabled_items = [f for f in report.factors if not f.enabled]
    assert len(disabled_items) == 3
    assert all(f.stance == "DISABLED" and f.weighted_contribution == 0.0 for f in disabled_items)


def test_conflicting_signals_and_delayed_warnings() -> None:
    cfg = default_direction_config()
    inputs = {
        "global_markets": (0.8, DataStatus.DELAYED_DATA, "US/EU rally"),
        "asian_markets": (0.6, DataStatus.LIVE_DATA, "Asia green"),
        "nifty_50": (-0.7, DataStatus.LIVE_DATA, "NIFTY selling off"),
        "sensex": (-0.65, DataStatus.LIVE_DATA, "SENSEX red"),
        "intraday_price_action": (-0.8, DataStatus.LIVE_DATA, "Intraday breakdown"),
    }
    report = compute_direction_report(cfg, inputs)
    assert len(report.conflicting_signals) == 1
    assert "divergence" in report.conflicting_signals[0].lower()
    assert any("DELAYED DATA" in w for w in report.delayed_data_warnings)
    assert len(report.missing_data_warnings) == 4  # india_vix, gift_nifty, market_breadth, smc_structure


def test_insufficient_data_guard() -> None:
    cfg = default_direction_config()
    # Only india_vix (weight 6% < min 25%) available -> INSUFFICIENT DATA
    inputs = {
        "india_vix": (0.0, DataStatus.LIVE_DATA, "Rising VIX"),
    }
    report = compute_direction_report(cfg, inputs)
    assert report.score is None
    assert report.bias == "INSUFFICIENT DATA"
    assert report.active_weight_coverage_pct < 25.0


def test_india_vix_rising_not_classified_bearish() -> None:
    vix = NormalizedQuote(
        symbol="INDIA VIX",
        display_name="India VIX",
        exchange="NSE",
        region=MarketRegion.INDIA_NSE,
        asset_class="VOLATILITY",
        last_price=18.2,
        previous_close=16.0,
        change=2.2,
        change_percent=13.75,
        status=DataStatus.LIVE_DATA,
        session_status=MarketSessionStatus.LIVE,
        provider="test",
    )
    sig, status, note = _eval_india_vix(vix)
    assert sig == 0.0
    assert status == DataStatus.LIVE_DATA
    assert "neutral" in note.lower()


def test_direction_endpoints_and_config_persistence() -> None:
    app = create_app()
    with TestClient(app) as client:
        cfg_resp = client.get("/api/direction/config")
        assert cfg_resp.status_code == 200
        cfg = cfg_resp.json()
        assert len(cfg["factors"]) == 9

        # Toggle global_markets off and update weight
        cfg["factors"][0]["enabled"] = False
        cfg["factors"][0]["weight"] = 15.0
        put_resp = client.put("/api/direction/config", json={"factors": cfg["factors"]})
        assert put_resp.status_code == 200
        assert put_resp.json()["factors"][0]["enabled"] is False
        assert put_resp.json()["factors"][0]["weight"] == 15.0

        eval_resp = client.get("/api/direction/evaluate")
        assert eval_resp.status_code == 200
        ev = eval_resp.json()
        assert ev["bias"] == "INSUFFICIENT DATA"
        assert ev["is_probability"] is False
        assert ev["factors"][0]["stance"] == "DISABLED"

        pre_resp = client.get("/api/direction/pre-market")
        assert pre_resp.status_code == 200
        assert pre_resp.json()["expected_opening"] == "UNAVAILABLE"

        # Reset defaults
        reset_resp = client.post("/api/direction/config/reset")
        assert reset_resp.status_code == 200
        assert reset_resp.json()["factors"][0]["enabled"] is True
