"""Tests for Phase 9 Risk Management, NSE/BSE Charges, Paper Trading, and Journal."""

from fastapi.testclient import TestClient

from app.main import create_app
from app.risk.calculator import (
    ChargeSchedule,
    RiskCalculationRequest,
    RiskLimitsConfig,
    calculate_risk_and_position,
    calculate_roundtrip_charges,
)


def test_position_sizing_and_nse_bse_charges() -> None:
    schedule = ChargeSchedule()
    limits = RiskLimitsConfig(max_risk_per_trade_pct=2.0)

    # Capital 100,000, risk 1% = 1,000 max risk; entry 1000, SL 990 (risk/unit = 10), target 1020
    # Recommended qty = floor(1000 / 10) = 100
    res = calculate_risk_and_position(
        RiskCalculationRequest(
            capital=100000.0,
            risk_percent=1.0,
            entry_price=1000.0,
            stop_loss=990.0,
            target=1020.0,
            exchange="NSE",
            side="BUY",
        ),
        schedule,
        limits,
    )
    assert res.max_risk_amount == 1000.0
    assert res.recommended_quantity == 100
    assert res.effective_quantity == 100
    assert res.gross_potential_loss == 1000.0
    assert res.gross_potential_profit == 2000.0
    assert res.risk_reward_gross == 2.0
    assert res.charges_at_target.total_charges > 0
    assert res.net_potential_profit == round(2000.0 - res.charges_at_target.total_charges, 2)
    assert res.net_potential_loss == round(1000.0 + res.charges_at_stop.total_charges, 2)

    # Verify NSE vs BSE charge difference
    ch_nse = calculate_roundtrip_charges(1000.0, 1020.0, 100, "NSE", schedule)
    ch_bse = calculate_roundtrip_charges(1000.0, 1020.0, 100, "BSE", schedule)
    assert ch_nse.exchange_txn != ch_bse.exchange_txn
    assert ch_nse.ipft > 0 and ch_bse.ipft == 0.0


def test_risk_validation_and_paper_trading_lifecycle() -> None:
    app = create_app()
    with TestClient(app) as client:
        # Invalid BUY (stop_loss >= entry_price) -> HTTP 422
        bad_resp = client.post(
            "/api/risk/calculate",
            json={
                "capital": 100000,
                "risk_percent": 1,
                "entry_price": 100,
                "stop_loss": 105,
                "target": 115,
                "side": "BUY",
            },
        )
        assert bad_resp.status_code == 422

        # Place paper BUY order with 2 bps slippage
        order_resp = client.post(
            "/api/paper/orders",
            json={
                "symbol": "RELIANCE",
                "exchange": "NSE",
                "side": "BUY",
                "quantity": 50,
                "entry_price": 1000.0,
                "stop_loss": 990.0,
                "target": 1020.0,
                "slippage_bps": 2.0,
                "strategy": "SSL Sweep + BOS",
                "trade_reason": "Swept PDL and reclaimed",
            },
        )
        assert order_resp.status_code == 200
        trade = order_resp.json()
        assert trade["status"] == "OPEN"
        # Buy entry suffers adverse 2 bps slippage: 1000 * 1.0002 = 1000.2
        assert trade["entry_price"] == 1000.2

        # Close trade at 1020.0 (exit suffers adverse 2 bps: 1020 * 0.9998 = 1019.8)
        close_resp = client.post(
            f"/api/paper/orders/{trade['id']}/close",
            json={"exit_price": 1020.0, "notes": "Hit target 1"},
        )
        assert close_resp.status_code == 200
        closed = close_resp.json()
        assert closed["status"] == "CLOSED"
        assert closed["exit_price"] == 1019.8
        assert closed["charges"] > 0
        assert closed["net_pnl"] < closed["gross_pnl"]

        # Update journal metadata
        patch_resp = client.patch(
            f"/api/paper/trades/{trade['id']}",
            json={"screenshot_ref": "chart_2026_12_04_rel.png", "notes": "Clean execution"},
        )
        assert patch_resp.status_code == 200
        assert patch_resp.json()["screenshot_ref"] == "chart_2026_12_04_rel.png"

        # Verify performance stats
        stats_resp = client.get("/api/paper/stats")
        assert stats_resp.status_code == 200
        stats = stats_resp.json()
        assert stats["total_trades"] >= 1
        assert stats["live_order_execution_enabled"] is False
        assert len(stats["strategy_performance"]) >= 1
