"""Integration tests for FastAPI market data REST & WebSocket endpoints."""

from fastapi.testclient import TestClient

from app.main import create_app


def test_health_and_data_sources_endpoints() -> None:
    app = create_app()
    with TestClient(app) as client:
        root_resp = client.get("/")
        assert root_resp.status_code == 200
        assert root_resp.json()["status"] == "ok"
        assert root_resp.json()["health"] == "/api/health"

        resp = client.get("/api/health")
        assert resp.status_code == 200
        body = resp.json()
        assert body["status"] == "ok"
        assert body["live_order_execution_enabled"] is False

        sources_resp = client.get("/api/sources")
        assert sources_resp.status_code == 200
        sources = sources_resp.json()
        assert len(sources) == 5
        ids = {s["adapter_id"] for s in sources}
        assert ids == {"nse_bse_feed", "broker_api", "global_markets", "gift_nifty", "india_vix"}

        toggle_resp = client.patch("/api/sources/global_markets", json={"enabled": False})
        assert toggle_resp.status_code == 200
        assert toggle_resp.json()["enabled"] is False


def test_market_instruments_sessions_quotes_and_ws() -> None:
    app = create_app()
    with TestClient(app) as client:
        inst_resp = client.get("/api/market/instruments")
        assert inst_resp.status_code == 200
        symbols = {item["symbol"] for item in inst_resp.json()}
        for required in [
            "NIFTY 50", "BANK NIFTY", "FINNIFTY", "SENSEX", "BANKEX",
            "GIFT NIFTY", "INDIA VIX", "DOW JONES", "S&P 500", "NASDAQ",
            "RUSSELL 2000", "VIX", "NIKKEI 225", "HANG SENG",
            "SHANGHAI COMPOSITE", "KOSPI", "DAX", "FTSE 100", "CAC 40",
        ]:
            assert required in symbols

        sess_resp = client.get("/api/market/sessions")
        assert sess_resp.status_code == 200
        assert "NSE" in sess_resp.json()["sessions"]

        quotes_resp = client.get("/api/market/quotes", params={"symbols": "NIFTY 50,DOW JONES"})
        assert quotes_resp.status_code == 200
        quotes = quotes_resp.json()
        assert len(quotes) == 2
        assert all(q["status"] == "DATA UNAVAILABLE" for q in quotes)

        candles_resp = client.get("/api/market/candles/NIFTY 50", params={"timeframe": "5m"})
        assert candles_resp.status_code == 200
        assert candles_resp.json()["status"] == "DATA UNAVAILABLE"

        with client.websocket_connect("/api/market/ws/quotes?symbols=NIFTY 50") as ws:
            msg = ws.receive_json()
            assert msg["type"] == "market_snapshot"
            assert len(msg["quotes"]) == 1
            assert len(msg["sources"]) == 5
