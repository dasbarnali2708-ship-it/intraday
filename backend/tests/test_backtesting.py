"""Tests for Phase 10 non-look-ahead Historical Backtesting Engine (Section 19)."""

import math

from fastapi.testclient import TestClient

from app.backtesting.engine import BacktestRequest, run_backtest
from app.main import create_app
from app.market_data.schemas import NormalizedCandle, Timeframe


def _wave_candles(count: int = 120, start_ts: int = 1700000100) -> list[NormalizedCandle]:
    bars: list[NormalizedCandle] = []
    price = 1000.0
    for i in range(count):
        delta = math.sin(i / 4.5) * 6.0 + (0.4 if i % 7 < 4 else -0.3)
        o = round(price, 2)
        c = round(price + delta, 2)
        h = round(max(o, c) + 2.5, 2)
        l = round(min(o, c) - 2.5, 2)
        vol = 2000.0 if i % 10 == 0 else 1000.0
        bars.append(NormalizedCandle(timestamp=start_ts + i * 300, open=o, high=h, low=l, close=c, volume=vol))
        price = c
    return bars


def test_backtest_next_bar_fill_charges_and_oos_split() -> None:
    bars = _wave_candles(120)
    req = BacktestRequest(
        symbol="NIFTY 50",
        exchange="NSE",
        timeframe=Timeframe.M5,
        strategy="EMA_CROSSOVER",
        initial_capital=100000.0,
        risk_percent_per_trade=1.0,
        stop_loss_pct=0.004,
        risk_reward_ratio=2.0,
        slippage_bps=2.0,
        out_of_sample_split_pct=0.3,
    )
    res = run_backtest(bars, req)
    assert res.overall.total_trades >= 1
    assert res.in_sample is not None and res.out_of_sample is not None
    assert "do not guarantee" in res.disclaimer.lower()
    assert len(res.equity_curve) >= 2
    for tr in res.trades:
        assert tr.charges > 0
        assert tr.net_pnl < tr.gross_pnl


def test_backtest_worst_case_intrabar_stop_loss_first() -> None:
    # Force an EMA bullish cross then an immediate huge volatile next bar hitting BOTH SL and Target
    bars: list[NormalizedCandle] = []
    ts = 1700000100
    for i in range(18):
        p = 100.0 - i * 0.4
        bars.append(NormalizedCandle(timestamp=ts + i * 300, open=p, high=p + 0.5, low=p - 0.5, close=p - 0.2, volume=1000))
    # Sharp rebound triggers EMA 9 > EMA 15 at bar 20
    for i in range(18, 22):
        p = 93.0 + (i - 17) * 2.5
        bars.append(NormalizedCandle(timestamp=ts + i * 300, open=p - 1, high=p + 1, low=p - 1.5, close=p, volume=1500))
    # Fill bar (index 22) + huge bar (index 23) hitting both +/- 15%
    bars.append(NormalizedCandle(timestamp=ts + 22 * 300, open=104.0, high=104.5, low=103.5, close=104.0, volume=1000))
    bars.append(NormalizedCandle(timestamp=ts + 23 * 300, open=104.0, high=120.0, low=88.0, close=118.0, volume=2000))
    bars.append(NormalizedCandle(timestamp=ts + 24 * 300, open=118.0, high=119.0, low=117.0, close=118.5, volume=1000))

    res = run_backtest(
        bars,
        BacktestRequest(strategy="EMA_CROSSOVER", stop_loss_pct=0.02, risk_reward_ratio=2.0, out_of_sample_split_pct=0.0),
    )
    assert any(t.exit_reason == "STOP_LOSS" for t in res.trades)


def test_backtest_no_lookahead_prefix_invariance() -> None:
    bars = _wave_candles(110)
    cutoff = 75
    cutoff_entry_limit = bars[cutoff - 2].timestamp

    for strat in ("EMA_CROSSOVER", "BOS_FOLLOW", "LIQUIDITY_SWEEP"):
        req = BacktestRequest(strategy=strat, out_of_sample_split_pct=0.0)  # type: ignore[arg-type]
        res_prefix = run_backtest(bars[:cutoff], req)
        res_full = run_backtest(bars, req)

        pre_entries = [(t.side, t.entry_timestamp, t.entry_price) for t in res_prefix.trades if t.entry_timestamp <= cutoff_entry_limit]
        full_entries = [(t.side, t.entry_timestamp, t.entry_price) for t in res_full.trades if t.entry_timestamp <= cutoff_entry_limit]
        assert pre_entries == full_entries


def test_backtest_rest_endpoint_and_unconfigured_guard() -> None:
    app = create_app()
    bars = [b.model_dump() for b in _wave_candles(80)]
    with TestClient(app) as client:
        # Unconfigured live symbol without candles -> HTTP 422
        unconf_resp = client.post("/api/backtest/run", json={"symbol": "NIFTY 50", "strategy": "BOS_FOLLOW"})
        assert unconf_resp.status_code == 422

        # All strategies run cleanly on provided historical series
        for strat in (
            "EMA_CROSSOVER",
            "RSI_REVERSAL",
            "VOLUME_BREAKOUT",
            "BOS_FOLLOW",
            "CHOCH_REVERSAL",
            "LIQUIDITY_SWEEP",
            "OB_REACTION",
            "FVG_REACTION",
            "SR_BREAKOUT",
        ):
            resp = client.post(
                "/api/backtest/run",
                json={"symbol": "RELIANCE", "strategy": strat, "candles": bars},
            )
            assert resp.status_code == 200
            body = resp.json()
            assert body["strategy"] == strat
            assert len(body["execution_assumptions"]) >= 4
