"""Exchange market session & holiday calendar logic (IST, US, Asia, Europe, GIFT NIFTY)."""

from datetime import date, datetime, time, timezone
from typing import Dict, Set, Tuple
from zoneinfo import ZoneInfo

from app.market_data.schemas import MarketRegion, MarketSessionStatus

IST = ZoneInfo("Asia/Kolkata")
UTC = timezone.utc

# Known NSE/BSE trading holidays (YYYY-MM-DD) for accurate session classification.
# Extendable via configuration/database without code changes.
INDIA_EXCHANGE_HOLIDAYS: Set[date] = {
    date(2026, 1, 26),  # Republic Day
    date(2026, 3, 3),   # Holi
    date(2026, 3, 26),  # Shri Ram Navami
    date(2026, 3, 31),  # Shri Mahavir Jayanti
    date(2026, 4, 3),   # Good Friday
    date(2026, 4, 14),  # Dr. Baba Saheb Ambedkar Jayanti
    date(2026, 5, 1),   # Maharashtra Day
    date(2026, 5, 28),  # Bakri Id
    date(2026, 6, 26),  # Muharram
    date(2026, 9, 14),  # Ganesh Chaturthi
    date(2026, 10, 2),  # Mahatma Gandhi Jayanti
    date(2026, 10, 20), # Dussehra
    date(2026, 11, 10), # Diwali-Balipratipada
    date(2026, 11, 24), # Prakash Gurpurb Sri Guru Nanak Dev Ji
    date(2026, 12, 25), # Christmas
}

REGION_TIMEZONES: Dict[MarketRegion, ZoneInfo] = {
    MarketRegion.INDIA_NSE: IST,
    MarketRegion.INDIA_BSE: IST,
    MarketRegion.INDIA_GIFT: IST,
    MarketRegion.US: ZoneInfo("America/New_York"),
    MarketRegion.ASIA: ZoneInfo("Asia/Tokyo"),
    MarketRegion.EUROPE: ZoneInfo("Europe/London"),
}

# Local exchange cash session windows (open, close)
EXCHANGE_SESSIONS: Dict[str, Tuple[time, time]] = {
    "NSE": (time(9, 15), time(15, 30)),
    "BSE": (time(9, 15), time(15, 30)),
    "NYSE": (time(9, 30), time(16, 0)),
    "NASDAQ": (time(9, 30), time(16, 0)),
    "CBOE": (time(9, 30), time(16, 15)),
    "TSE": (time(9, 0), time(15, 0)),
    "HKEX": (time(9, 30), time(16, 0)),
    "SSE": (time(9, 30), time(15, 0)),
    "KRX": (time(9, 0), time(15, 30)),
    "XETRA": (time(9, 0), time(17, 30)),
    "LSE": (time(8, 0), time(16, 30)),
    "EURONEXT": (time(9, 0), time(17, 30)),
}

EXCHANGE_TIMEZONES: Dict[str, ZoneInfo] = {
    "NSE": IST,
    "BSE": IST,
    "NSEIX": IST,
    "NYSE": ZoneInfo("America/New_York"),
    "NASDAQ": ZoneInfo("America/New_York"),
    "CBOE": ZoneInfo("America/Chicago"),
    "TSE": ZoneInfo("Asia/Tokyo"),
    "HKEX": ZoneInfo("Asia/Hong_Kong"),
    "SSE": ZoneInfo("Asia/Shanghai"),
    "KRX": ZoneInfo("Asia/Seoul"),
    "XETRA": ZoneInfo("Europe/Berlin"),
    "LSE": ZoneInfo("Europe/London"),
    "EURONEXT": ZoneInfo("Europe/Paris"),
}


def get_exchange_session_status(
    exchange: str,
    now_utc: datetime | None = None,
    extra_holidays: Set[date] | None = None,
) -> MarketSessionStatus:
    """Determine accurate session status (PRE_OPEN, LIVE, POST_CLOSE, CLOSED, HOLIDAY)."""
    now = now_utc.astimezone(UTC) if now_utc else datetime.now(UTC)
    ex = exchange.upper()
    tz = EXCHANGE_TIMEZONES.get(ex, IST)
    local_dt = now.astimezone(tz)
    local_date = local_dt.date()
    local_time = local_dt.time()

    holidays = INDIA_EXCHANGE_HOLIDAYS | (extra_holidays or set())
    if ex in {"NSE", "BSE", "NSEIX"} and local_date in holidays:
        return MarketSessionStatus.HOLIDAY

    # Weekends (Saturday=5, Sunday=6); GIFT NIFTY session 2 closes Saturday 02:45 IST
    weekday = local_dt.weekday()
    if ex == "NSEIX":
        # GIFT NIFTY runs Session 1: 06:30-15:40 IST, Session 2: 16:35-02:45 IST (next day)
        if weekday == 6:
            return MarketSessionStatus.CLOSED
        if weekday == 5 and local_time > time(2, 45):
            return MarketSessionStatus.CLOSED
        if weekday == 0 and local_time < time(6, 30):
            return MarketSessionStatus.CLOSED
        if time(6, 30) <= local_time <= time(15, 40):
            return MarketSessionStatus.LIVE
        if local_time >= time(16, 35) or local_time <= time(2, 45):
            return MarketSessionStatus.LIVE
        return MarketSessionStatus.CLOSED

    if weekday >= 5:
        return MarketSessionStatus.CLOSED

    if ex in {"NSE", "BSE"}:
        if time(9, 0) <= local_time < time(9, 15):
            return MarketSessionStatus.PRE_OPEN
        if time(9, 15) <= local_time <= time(15, 30):
            return MarketSessionStatus.LIVE
        if time(15, 30) < local_time <= time(16, 0):
            return MarketSessionStatus.POST_CLOSE
        return MarketSessionStatus.CLOSED

    open_t, close_t = EXCHANGE_SESSIONS.get(ex, (time(9, 30), time(16, 0)))
    if open_t <= local_time <= close_t:
        return MarketSessionStatus.LIVE
    return MarketSessionStatus.CLOSED
