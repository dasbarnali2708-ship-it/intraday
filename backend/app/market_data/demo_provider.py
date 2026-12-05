"""Explicit opt-in DEMO DATA replay generator (strictly labeled DEMO DATA, never LIVE DATA)."""

import math
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Tuple

from app.market_data.instruments import get_instrument
from app.market_data.schemas import (
    DataStatus,
    MarketBreadthData,
    MarketRegion,
    NormalizedCandle,
    NormalizedCandleSeries,
    NormalizedQuote,
    Timeframe,
)
from app.market_data.sessions import get_exchange_session_status
from app.market_data.validation import compute_direction

# Deterministic baseline prices & daily drifts for simulated offline testing ONLY
_DEMO_BASELINES: Dict[str, Tuple[float, float]] = {
    # Indian Indices & Volatility
    "NIFTY 50": (24350.0, 0.58),
    "BANK NIFTY": (52410.0, 0.72),
    "FINNIFTY": (24120.0, 0.49),
    "NIFTY MIDCAP SELECT": (12840.0, 0.85),
    "NIFTY NEXT 50": (71250.0, 0.64),
    "INDIA VIX": (13.85, -3.20),
    "GIFT NIFTY": (24445.0, 0.39),
    "SENSEX": (80280.0, 0.54),
    "BANKEX": (59640.0, 0.68),
    # US Markets
    "DOW JONES": (44780.0, 0.42),
    "S&P 500": (6075.0, 0.51),
    "NASDAQ": (19720.0, 0.78),
    "RUSSELL 2000": (2415.0, 0.35),
    "VIX": (13.40, -2.50),
    # Asian Markets
    "NIKKEI 225": (39340.0, 0.65),
    "HANG SENG": (19850.0, -0.32),
    "SHANGHAI COMPOSITE": (3385.0, 0.18),
    "KOSPI": (2485.0, 0.44),
    # European Markets
    "DAX": (20340.0, 0.48),
    "FTSE 100": (8345.0, 0.22),
    "CAC 40": (7410.0, -0.15),
    # Liquid Indian Equities
    "RELIANCE": (1294.5, 1.45),
    "HDFCBANK": (1842.0, 1.12),
    "ICICIBANK": (1328.0, 0.95),
    "INFY": (1915.0, 1.82),
    "TCS": (4380.0, -0.64),
    "SBIN": (848.0, 1.25),
    "TATAMOTORS": (796.0, -1.18),
    "RELIANCE.BSE": (1294.1, 1.41),
}


def build_demo_quote(symbol: str) -> NormalizedQuote:
    """Return a clearly labeled DEMO DATA quote (is_simulated=True, never LIVE DATA)."""
    sym = symbol.strip().upper()
    meta = get_instrument(sym)
    prev_close, pct = _DEMO_BASELINES.get(sym, (1000.0, 0.5))
    last_price = round(prev_close * (1.0 + pct / 100.0), 2)
    change = round(last_price - prev_close, 2)
    high_p = round(max(last_price, prev_close) * 1.0035, 2)
    low_p = round(min(last_price, prev_close) * 0.9965, 2)
    open_p = round(prev_close * (1.0 + (pct * 0.35) / 100.0), 2)
    now = datetime.now(timezone.utc)

    exchange = meta.exchange if meta else "NSE"
    asset_class = meta.asset_class if meta else "EQUITY"
    is_index = asset_class == "INDEX"
    vol = None if is_index else float(int(1_250_000 + abs(pct) * 420_000))

    extras: dict = {}
    if sym == "NIFTY 50":
        extras = {
            "week_52_high": 26277.35,
            "week_52_low": 20507.80,
            "pe": 22.4,
            "pb": 3.6,
            "dividend_yield": 1.24,
        }

    return NormalizedQuote(
        symbol=meta.symbol if meta else sym,
        display_name=meta.display_name if meta else sym,
        exchange=exchange,
        region=meta.region if meta else MarketRegion.INDIA_NSE,
        asset_class=asset_class,
        last_price=last_price,
        previous_close=prev_close,
        open_price=open_p,
        high_price=high_p,
        low_price=low_p,
        change=change,
        change_percent=pct,
        volume=vol,
        volume_is_proxy=False,
        volume_source_note="Index spot feed (no direct index volume)" if is_index else None,
        turnover=round(vol * last_price / 1e7, 2) if vol else None,
        direction=compute_direction(last_price, prev_close),
        status=DataStatus.DEMO_DATA,
        session_status=get_exchange_session_status(exchange, now_utc=now),
        is_simulated=True,
        data_delay_seconds=0,
        provider="Demo Replay (Simulated)",
        verification_url=meta.verification_url if meta else None,
        timestamp=now,
        missing_reason=None,
        **extras,
    )


def build_demo_candles(symbol: str, timeframe: Timeframe, limit: int = 200) -> NormalizedCandleSeries:
    """Generate deterministic simulated OHLCV series across 2 sessions for SMC/Liquidity/Indicator preview."""
    sym = symbol.strip().upper()
    meta = get_instrument(sym)
    exchange = meta.exchange if meta else "NSE"
    asset_class = meta.asset_class if meta else "EQUITY"
    base_price, drift_pct = _DEMO_BASELINES.get(sym, (1000.0, 0.5))

    step = timeframe.seconds
    count = max(60, min(limit, 300))
    # Anchor end to a recent completed bucket boundary
    now = datetime.now(timezone.utc)
    end_epoch = (int(now.timestamp()) // step) * step
    start_epoch = end_epoch - count * step

    # Deterministic wave + liquidity sweep + BOS structure pattern
    seed = sum(ord(ch) for ch in sym) % 17
    candles: List[NormalizedCandle] = []
    price = base_price * 0.992

    for i in range(count):
        ts = start_epoch + i * step
        wave = math.sin((i + seed) / 5.0) * (base_price * 0.0018)
        trend = (drift_pct / 100.0) * base_price * (i / count)
        target_close = base_price * 0.992 + trend + wave
        o = round(price, 2)
        c = round(target_close, 2)
        wick_up = abs(math.cos(i * 0.7)) * (base_price * 0.0014)
        wick_dn = abs(math.sin(i * 0.9)) * (base_price * 0.0014)
        # Inject clear SSL sweep & rejection near 80% of series and BOS near 90%
        if i == int(count * 0.82):
            wick_dn *= 3.2
        if i == int(count * 0.91):
            c = round(max(o, c) + base_price * 0.0025, 2)
        h = round(max(o, c) + wick_up, 2)
        l = round(min(o, c) - wick_dn, 2)
        vol = 0.0 if asset_class == "INDEX" else round(12000.0 + abs(c - o) * 850.0 + (18000.0 if i % 12 == 0 else 0.0), 0)
        candles.append(NormalizedCandle(timestamp=ts, open=o, high=h, low=l, close=c, volume=vol, is_closed=True))
        price = c

    return NormalizedCandleSeries(
        symbol=meta.symbol if meta else sym,
        exchange=exchange,
        timeframe=timeframe,
        provider="Demo Replay (Simulated)",
        status=DataStatus.DEMO_DATA,
        session_status=get_exchange_session_status(exchange, now_utc=now),
        is_simulated=True,
        volume_is_proxy=False,
        volume_source_note="Simulated index bars (no direct index volume)" if asset_class == "INDEX" else "Simulated equity OHLCV bars",
        candles=candles[-limit:],
        last_updated=now,
        data_delay_seconds=0,
        validation_warnings=["DEMO DATA (SIMULATED): Sample series for offline UI & strategy verification only."],
    )


def build_demo_breadth(exchange: str) -> MarketBreadthData:
    ex = exchange.upper()
    adv = 1420 if ex == "NSE" else 2180
    dec = 890 if ex == "NSE" else 1640
    unch = 110 if ex == "NSE" else 185
    return MarketBreadthData(
        exchange=ex,
        advances=adv,
        declines=dec,
        unchanged=unch,
        ad_ratio=round(adv / dec, 2),
        turnover=84520.5 if ex == "NSE" else 9420.25,
        total_volume=3420000000.0 if ex == "NSE" else 610000000.0,
        status=DataStatus.DEMO_DATA,
        provider="Demo Replay (Simulated)",
        is_simulated=True,
        timestamp=datetime.now(timezone.utc),
    )
