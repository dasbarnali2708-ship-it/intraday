"""Tests for Phase 3 market overview aggregation & global sentiment classification."""

from fastapi.testclient import TestClient

from app.main import create_app
from app.market_data.overview import compute_global_sentiment
from app.market_data.schemas import DataStatus, MarketRegion, MarketSessionStatus, NormalizedQuote


def _make_quote(symbol: str, direction: str, price: float | None = 100.0, asset_class: str = "INDEX") -> NormalizedQuote:
    return NormalizedQuote(
        symbol=symbol,
        display_name=symbol,
        exchange="NYSE",
        region=MarketRegion.US,
        asset_class=asset_class,
        last_price=price,
        direction=direction,  # type: ignore[arg-type]
        status=DataStatus.LIVE_DATA if price is not None else DataStatus.DATA_UNAVAILABLE,
        session_status=MarketSessionStatus.LIVE,
        provider="test",
    )


def test_global_sentiment_excludes_vix_and_classifies_honestly() -> None:
    # All unavailable -> UNAVAILABLE
    sentiment, _, _, _, _, unavail = compute_global_sentiment([
        _make_quote("DOW JONES", "UNKNOWN", None),
        _make_quote("VIX", "BEARISH", 15.0, asset_class="VOLATILITY"),
    ])
    assert sentiment == "UNAVAILABLE"
    assert unavail == 1

    # Majority positive
    sentiment, _, pos, neg, _, _ = compute_global_sentiment([
        _make_quote("DOW JONES", "BULLISH"),
        _make_quote("S&P 500", "BULLISH"),
        _make_quote("NASDAQ", "BULLISH"),
        _make_quote("VIX", "BEARISH", asset_class="VOLATILITY"),
    ])
    assert sentiment == "POSITIVE"
    assert pos == 3 and neg == 0

    # Mixed
    sentiment, _, _, _, _, _ = compute_global_sentiment([
        _make_quote("DOW JONES", "BULLISH"),
        _make_quote("S&P 500", "BEARISH"),
        _make_quote("DAX", "BULLISH"),
        _make_quote("FTSE 100", "BEARISH"),
    ])
    assert sentiment == "MIXED"


def test_dashboard_nse_bse_global_endpoints() -> None:
    app = create_app()
    with TestClient(app) as client:
        g_resp = client.get("/api/market/global")
        assert g_resp.status_code == 200
        g_data = g_resp.json()
        assert len(g_data["us_markets"]) == 5
        assert len(g_data["asian_markets"]) == 5
        assert len(g_data["european_markets"]) == 3
        assert g_data["sentiment"] == "UNAVAILABLE"

        nse_resp = client.get("/api/market/nse")
        assert nse_resp.status_code == 200
        assert len(nse_resp.json()["indices"]) == 5

        bse_resp = client.get("/api/market/bse")
        assert bse_resp.status_code == 200
        assert len(bse_resp.json()["indices"]) == 2

        dash_resp = client.get("/api/market/dashboard")
        assert dash_resp.status_code == 200
        dash = dash_resp.json()
        assert len(dash["sources"]) == 5
        assert dash["gift_nifty"]["opening_indication"] == "UNAVAILABLE"
