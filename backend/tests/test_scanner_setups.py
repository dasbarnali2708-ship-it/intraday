"""Tests for Phase 8 Stock Scanner, Trade Setup Engine, and Watchlist Alerts."""

from fastapi.testclient import TestClient

from app.analysis.chart_service import analyze_candle_series
from app.main import create_app
from app.market_data.schemas import DataStatus, MarketSessionStatus, NormalizedCandle, Timeframe
from app.setups.engine import SetupRuleConfig, generate_trade_setup


def _bar(idx: int, o: float, h: float, l: float, c: float, vol: float = 1000.0) -> NormalizedCandle:
    return NormalizedCandle(
        timestamp=1700000100 + idx * 300,
        open=o,
        high=h,
        low=l,
        close=c,
        volume=vol,
    )


def _bullish_bos_series() -> list[NormalizedCandle]:
    bars = [
        _bar(0, 100, 102, 99, 101, 1000),
        _bar(1, 101, 103, 100, 102, 1000),
        _bar(2, 102, 105, 101, 104, 1000),  # Swing high 105
        _bar(3, 104, 104, 100, 101, 900),
        _bar(4, 101, 102, 98, 99, 900),     # Swing low 98
        _bar(5, 99, 101, 98.5, 100, 950),
        _bar(6, 100, 103, 99.5, 102, 1100),
        _bar(7, 102, 104, 101, 103, 1100),
        _bar(8, 103, 104, 101, 102, 1000),
    ]
    # Build > 15 bars so EMA 9/15 and RSI 14 are valid, ending with Bullish BOS > 105 on strong volume
    for i in range(9, 20):
        bars.append(_bar(i, 101 + (i - 9) * 0.3, 103 + (i - 9) * 0.3, 100 + (i - 9) * 0.2, 102 + (i - 9) * 0.3, 1100))
    # Last bearish OB candle then strong BOS breakout bar
    bars.append(_bar(20, 104.5, 105.0, 103.0, 103.5, 1000))
    bars.append(_bar(21, 103.5, 108.5, 103.5, 108.0, 2200))
    return bars


def test_trade_setup_buy_and_no_trade_guards() -> None:
    bars = _bullish_bos_series()
    analysis = analyze_candle_series(
        symbol="RELIANCE",
        exchange="NSE",
        timeframe=Timeframe.M5,
        provider="test",
        status=DataStatus.DEMO_DATA,
        session_status=MarketSessionStatus.LIVE,
        candles=bars,
        is_simulated=True,
    )
    setup = generate_trade_setup(analysis, rules=SetupRuleConfig(min_confirmations=4, min_risk_reward=1.5))
    assert setup.direction == "BUY"
    assert setup.entry_zone_high is not None and setup.stop_loss is not None
    assert setup.stop_loss < setup.entry_zone_high
    assert setup.target_1 is not None and setup.target_2 is not None and setup.target_3 is not None
    assert setup.target_1 > setup.entry_zone_high
    assert setup.risk_reward is not None and setup.risk_reward >= 1.5
    assert len(setup.confirmation_factors) >= 4

    # High min_confirmations guard -> NO_TRADE
    strict_setup = generate_trade_setup(analysis, rules=SetupRuleConfig(min_confirmations=7))
    assert strict_setup.direction == "NO_TRADE"
    assert strict_setup.no_trade_reason is not None

    # Empty data -> NO_TRADE
    empty_analysis = analyze_candle_series(
        symbol="RELIANCE",
        exchange="NSE",
        timeframe=Timeframe.M5,
        provider="unconfigured",
        status=DataStatus.DATA_UNAVAILABLE,
        session_status=MarketSessionStatus.CLOSED,
        candles=[],
        missing_reason="Missing feed",
    )
    no_data_setup = generate_trade_setup(empty_analysis)
    assert no_data_setup.direction == "NO_TRADE"


def test_scanner_and_watchlist_deduplicated_alerts() -> None:
    app = create_app()
    bars = [b.model_dump() for b in _bullish_bos_series()]

    with TestClient(app) as client:
        # 1. Scanner on custom candles for RELIANCE
        scan_resp = client.post(
            "/api/scanner/scan",
            json={
                "filters": {"exchange": "NSE", "timeframe": "5m", "require_bos": True, "ema_crossover": "BULLISH"},
                "custom_series": {"RELIANCE": _bullish_bos_series() and bars},
            },
        )
        assert scan_resp.status_code == 200
        scan = scan_resp.json()
        assert scan["matched_count"] == 1
        assert scan["results"][0]["symbol"] == "RELIANCE"
        assert "RELIANCE" not in scan["unavailable_symbols"]

        # 2. Setup endpoint on custom candles
        setup_resp = client.post(
            "/api/setups/evaluate",
            json={"symbol": "RELIANCE", "exchange": "NSE", "timeframe": "5m", "candles": bars, "is_simulated": True},
        )
        assert setup_resp.status_code == 200
        assert setup_resp.json()["direction"] == "BUY"

        # 3. Watchlist + deduplicated alerts
        wl_resp = client.get("/api/watchlists")
        assert wl_resp.status_code == 200
        wl_id = wl_resp.json()[0]["id"]

        rule_resp = client.post(
            "/api/watchlists/alerts",
            json={"watchlist_id": wl_id, "symbol": "RELIANCE", "timeframe": "5m", "condition_type": "BOS"},
        )
        assert rule_resp.status_code == 200

        # First evaluation triggers 1 BOS alert
        ev1 = client.post("/api/watchlists/alerts/evaluate", json={"custom_series": {"RELIANCE": bars}})
        assert ev1.status_code == 200
        assert len(ev1.json()) == 1

        # Second evaluation of exact same candle state triggers 0 duplicate alerts
        ev2 = client.post("/api/watchlists/alerts/evaluate", json={"custom_series": {"RELIANCE": bars}})
        assert ev2.status_code == 200
        assert len(ev2.json()) == 0
