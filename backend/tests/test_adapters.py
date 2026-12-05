"""Tests for market data adapters, missing credential honesty, GIFT NIFTY & India VIX logic."""

import pytest

from app.core.config import Settings
from app.core.exceptions import RateLimitExceededError
from app.market_data.adapters.gift_nifty import evaluate_gift_nifty_opening
from app.market_data.adapters.india_vix import classify_india_vix_trend
from app.market_data.cache import TokenBucketRateLimiter
from app.market_data.registry import DataSourceRegistry
from app.market_data.schemas import DataStatus, MarketRegion, MarketSessionStatus, NormalizedQuote, Timeframe


@pytest.mark.asyncio
async def test_unconfigured_adapters_never_fake_live_data() -> None:
    settings = Settings(_env_file=None, ALLOW_DEMO_DATA=False, ENABLE_PUBLIC_MARKET_FEED=False)
    registry = DataSourceRegistry(settings)

    health_list = registry.get_all_health()
    assert len(health_list) == 5
    for item in health_list:
        assert item.configured is False
        assert item.connection_status == "UNCONFIGURED"
        assert item.data_status == DataStatus.DATA_UNAVAILABLE
        assert len(item.missing_requirements) >= 1

    nifty_quote = await registry.get_quote("NIFTY 50")
    assert nifty_quote.status == DataStatus.DATA_UNAVAILABLE
    assert nifty_quote.last_price is None
    assert nifty_quote.is_simulated is False
    assert nifty_quote.missing_reason is not None

    dow_quote = await registry.get_quote("DOW JONES")
    assert dow_quote.status == DataStatus.DATA_UNAVAILABLE
    assert dow_quote.last_price is None

    candles = await registry.get_candles("RELIANCE", Timeframe.M5)
    assert candles.status == DataStatus.DATA_UNAVAILABLE
    assert candles.candles == []


def test_gift_nifty_gap_indication() -> None:
    base_quote = NormalizedQuote(
        symbol="GIFT NIFTY",
        display_name="GIFT NIFTY",
        exchange="NSEIX",
        region=MarketRegion.INDIA_GIFT,
        asset_class="FUTURES",
        last_price=24650.0,
        previous_close=24500.0,
        status=DataStatus.LIVE_DATA,
        session_status=MarketSessionStatus.LIVE,
        provider="test",
    )
    analysis = evaluate_gift_nifty_opening(base_quote, nifty_prev_close=24500.0)
    assert analysis.opening_indication == "POSSIBLE_GAP_UP"
    assert analysis.implied_gap_points == 150.0
    assert "does not guarantee" in analysis.disclaimer.lower()

    flat_quote = base_quote.model_copy(update={"last_price": 24510.0})
    flat_analysis = evaluate_gift_nifty_opening(flat_quote, nifty_prev_close=24500.0)
    assert flat_analysis.opening_indication == "FLAT_OPENING"

    down_quote = base_quote.model_copy(update={"last_price": 24350.0})
    down_analysis = evaluate_gift_nifty_opening(down_quote, nifty_prev_close=24500.0)
    assert down_analysis.opening_indication == "POSSIBLE_GAP_DOWN"


def test_india_vix_rising_is_not_classified_as_bearish() -> None:
    vix_quote = NormalizedQuote(
        symbol="INDIA VIX",
        display_name="India VIX",
        exchange="NSE",
        region=MarketRegion.INDIA_NSE,
        asset_class="VOLATILITY",
        last_price=16.5,
        previous_close=15.0,
        change=1.5,
        change_percent=10.0,
        status=DataStatus.LIVE_DATA,
        session_status=MarketSessionStatus.LIVE,
        provider="test",
    )
    analysis = classify_india_vix_trend(vix_quote)
    assert analysis.volatility_trend == "RISING_VOLATILITY"
    assert "bearish" not in analysis.interpretation_note.lower()


@pytest.mark.asyncio
async def test_rate_limiter_enforces_capacity() -> None:
    limiter = TokenBucketRateLimiter(provider="test", capacity=2, refill_per_second=0.01)
    await limiter.acquire()
    await limiter.acquire()
    with pytest.raises(RateLimitExceededError):
        await limiter.acquire()


@pytest.mark.asyncio
async def test_mocked_broker_and_global_adapter_normalization(monkeypatch: pytest.MonkeyPatch) -> None:
    from datetime import datetime, timezone
    import httpx

    settings = Settings(
        _env_file=None,
        KITE_API_KEY="kite_key_secret",
        KITE_ACCESS_TOKEN="kite_token_secret",
        TWELVE_DATA_API_KEY="td_key_secret",
    )
    registry = DataSourceRegistry(settings)
    assert registry.broker.is_configured() is True
    assert registry.global_markets.is_configured() is True

    now_iso = datetime.now(timezone.utc).isoformat()
    now_epoch = int(datetime.now(timezone.utc).timestamp())

    def mock_handler(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        if "api.kite.trade/quote" in url:
            return httpx.Response(
                200,
                json={
                    "status": "success",
                    "data": {
                        "NSE:NIFTY 50": {
                            "last_price": 24510.5,
                            "timestamp": now_iso,
                            "ohlc": {"open": 24420.0, "high": 24550.0, "low": 24390.0, "close": 24400.0},
                        }
                    },
                },
            )
        if "api.twelvedata.com/quote" in url:
            return httpx.Response(
                200,
                json={
                    "symbol": "DJI",
                    "close": "44850.25",
                    "previous_close": "44700.00",
                    "open": "44720.00",
                    "high": "44900.00",
                    "low": "44680.00",
                    "change": "150.25",
                    "percent_change": "0.336",
                    "timestamp": now_epoch,
                },
            )
        return httpx.Response(500, json={"error": "simulated failure"})

    transport = httpx.MockTransport(mock_handler)
    monkeypatch.setattr(
        registry.broker,
        "_http_client",
        lambda headers=None: httpx.AsyncClient(transport=transport, headers=headers or {}),
    )
    monkeypatch.setattr(
        registry.global_markets,
        "_http_client",
        lambda headers=None: httpx.AsyncClient(transport=transport, headers=headers or {}),
    )

    nifty = await registry.get_quote("NIFTY 50")
    assert nifty.last_price == 24510.5
    assert nifty.direction == "BULLISH"
    assert nifty.is_simulated is False
    assert nifty.volume is None
    assert "no direct index volume" in (nifty.volume_source_note or "").lower()

    dow = await registry.get_quote("DOW JONES")
    assert dow.last_price == 44850.25
    assert dow.direction == "BULLISH"
    assert dow.provider == "Twelve Data"

    # Simulate provider failure on unmapped/failing request -> error recorded & DATA UNAVAILABLE returned
    registry.global_markets.cache.clear()

    def failing_handler(_: httpx.Request) -> httpx.Response:
        return httpx.Response(503, json={"message": "upstream outage"})

    monkeypatch.setattr(
        registry.global_markets,
        "_http_client",
        lambda headers=None: httpx.AsyncClient(transport=httpx.MockTransport(failing_handler), headers=headers or {}),
    )
    failed_sp = await registry.get_quote("S&P 500")
    assert failed_sp.status == DataStatus.DATA_UNAVAILABLE
    assert failed_sp.last_price is None
    assert registry.global_markets.health().error_status is not None


def test_explicit_demo_mode_toggle_labels_simulated_never_live() -> None:
    from fastapi.testclient import TestClient
    from app.main import create_app

    app = create_app()
    with TestClient(app) as client:
        # Default: DATA UNAVAILABLE
        q_off = client.get("/api/market/quote/NIFTY 50").json()
        assert q_off["status"] == "DATA UNAVAILABLE"
        assert q_off["last_price"] is None

        # Enable explicit DEMO DATA mode
        on_resp = client.post("/api/sources/demo-mode", json={"enabled": True})
        assert on_resp.status_code == 200
        assert on_resp.json()["demo_mode_active"] is True

        q_on = client.get("/api/market/quote/NIFTY 50").json()
        assert q_on["status"] == "DEMO DATA"
        assert q_on["is_simulated"] is True
        assert q_on["last_price"] is not None

        # Live adapters still honestly report UNCONFIGURED
        sources = client.get("/api/sources").json()
        assert all(s["configured"] is False and s["connection_status"] == "UNCONFIGURED" for s in sources)

        # Turn off again
        client.post("/api/sources/demo-mode", json={"enabled": False})


@pytest.mark.asyncio
async def test_public_market_feed_adapter_normalization_and_3m_aggregation(monkeypatch: pytest.MonkeyPatch) -> None:
    import httpx
    from datetime import datetime, timezone

    settings = Settings(_env_file=None, ALLOW_DEMO_DATA=False, ENABLE_PUBLIC_MARKET_FEED=True)
    registry = DataSourceRegistry(settings)
    now_epoch = int(datetime.now(timezone.utc).timestamp())
    base_ts = (now_epoch // 180) * 180 - 360

    def mock_yahoo(_: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "chart": {
                    "result": [
                        {
                            "meta": {
                                "regularMarketPrice": 25698.9,
                                "previousClose": 25670.0,
                                "regularMarketDayHigh": 25802.65,
                                "regularMarketDayLow": 25457.15,
                                "regularMarketVolume": 0,
                                "fiftyTwoWeekHigh": 26373.2,
                                "fiftyTwoWeekLow": 22179.9,
                                "regularMarketTime": now_epoch - 120,
                                "exchangeDataDelayedBy": 0,
                            },
                            "timestamp": [base_ts, base_ts + 60, base_ts + 120, base_ts + 180],
                            "indicators": {
                                "quote": [
                                    {
                                        "open": [25650.0, 25660.0, 25670.0, 25680.0],
                                        "high": [25665.0, 25680.0, 25685.0, 25705.0],
                                        "low": [25645.0, 25655.0, 25665.0, 25675.0],
                                        "close": [25660.0, 25670.0, 25680.0, 25698.9],
                                        "volume": [0, 0, 0, 0],
                                    }
                                ]
                            },
                        }
                    ]
                }
            },
        )

    transport = httpx.MockTransport(mock_yahoo)
    monkeypatch.setattr(
        registry.public_feed,
        "_http_client",
        lambda: httpx.AsyncClient(transport=transport),
    )

    quote = await registry.get_quote("NIFTY 50")
    assert quote.last_price == 25698.9
    assert quote.previous_close == 25670.0
    assert quote.week_52_high == 26373.2
    assert quote.is_simulated is False
    assert quote.status in {DataStatus.DELAYED_DATA, DataStatus.MARKET_CLOSED}
    assert quote.volume is None  # Never invent index volume

    candles_3m = await registry.get_candles("NIFTY 50", Timeframe.M3)
    assert len(candles_3m.candles) == 2
    assert candles_3m.candles[0].open == 25650.0
    assert candles_3m.candles[0].high == 25685.0
    assert candles_3m.candles[0].low == 25645.0
    assert candles_3m.candles[0].close == 25680.0

