"""Tests for exchange session hours and Indian market holidays."""

from datetime import datetime, timezone

from app.market_data.schemas import MarketSessionStatus
from app.market_data.sessions import get_exchange_session_status


def test_nse_pre_open_live_post_close_and_closed() -> None:
    # 2026-12-04 is a Friday (not a holiday). IST = UTC + 5:30.
    pre_open_utc = datetime(2026, 12, 4, 3, 35, tzinfo=timezone.utc)  # 09:05 IST
    live_utc = datetime(2026, 12, 4, 5, 0, tzinfo=timezone.utc)       # 10:30 IST
    post_close_utc = datetime(2026, 12, 4, 10, 15, tzinfo=timezone.utc)  # 15:45 IST
    closed_utc = datetime(2026, 12, 4, 16, 0, tzinfo=timezone.utc)   # 21:30 IST

    assert get_exchange_session_status("NSE", pre_open_utc) == MarketSessionStatus.PRE_OPEN
    assert get_exchange_session_status("NSE", live_utc) == MarketSessionStatus.LIVE
    assert get_exchange_session_status("BSE", post_close_utc) == MarketSessionStatus.POST_CLOSE
    assert get_exchange_session_status("NSE", closed_utc) == MarketSessionStatus.CLOSED


def test_nse_holiday_and_weekend() -> None:
    # 2026-01-26 Republic Day (Monday)
    republic_day = datetime(2026, 1, 26, 6, 0, tzinfo=timezone.utc)
    assert get_exchange_session_status("NSE", republic_day) == MarketSessionStatus.HOLIDAY
    assert get_exchange_session_status("BSE", republic_day) == MarketSessionStatus.HOLIDAY

    # 2026-12-05 Saturday
    saturday = datetime(2026, 12, 5, 6, 0, tzinfo=timezone.utc)
    assert get_exchange_session_status("NSE", saturday) == MarketSessionStatus.CLOSED


def test_gift_nifty_dual_session() -> None:
    # Friday 22:00 IST -> 16:30 UTC (Session 2 is LIVE)
    session2_utc = datetime(2026, 12, 4, 16, 30, tzinfo=timezone.utc)
    assert get_exchange_session_status("NSEIX", session2_utc) == MarketSessionStatus.LIVE

    # Friday 16:00 IST -> 10:30 UTC (break between Session 1 & 2)
    break_utc = datetime(2026, 12, 4, 10, 30, tzinfo=timezone.utc)
    assert get_exchange_session_status("NSEIX", break_utc) == MarketSessionStatus.CLOSED
