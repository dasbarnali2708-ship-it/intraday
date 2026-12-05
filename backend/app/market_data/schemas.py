"""Normalized market-data schemas shared across all platform modules."""

from datetime import datetime
from enum import Enum
from typing import Dict, List, Literal, Optional

from pydantic import BaseModel, Field


class DataStatus(str, Enum):
    """Explicit data provenance & freshness classification (Section 3.6)."""

    LIVE_DATA = "LIVE DATA"
    DELAYED_DATA = "DELAYED DATA"
    DEMO_DATA = "DEMO DATA"
    MARKET_CLOSED = "MARKET CLOSED"
    DATA_UNAVAILABLE = "DATA UNAVAILABLE"


class MarketSessionStatus(str, Enum):
    """Exchange trading session state."""

    PRE_OPEN = "PRE_OPEN"
    LIVE = "LIVE"
    POST_CLOSE = "POST_CLOSE"
    CLOSED = "CLOSED"
    HOLIDAY = "HOLIDAY"


class MarketRegion(str, Enum):
    """Supported regional market groups."""

    INDIA_NSE = "INDIA_NSE"
    INDIA_BSE = "INDIA_BSE"
    INDIA_GIFT = "INDIA_GIFT"
    US = "US"
    ASIA = "ASIA"
    EUROPE = "EUROPE"


class AdapterCategory(str, Enum):
    """Data source adapter categories (Section 3.6)."""

    NSE_BSE = "NSE_BSE"
    BROKER = "BROKER"
    GLOBAL = "GLOBAL"
    GIFT_NIFTY = "GIFT_NIFTY"
    INDIA_VIX = "INDIA_VIX"


class Timeframe(str, Enum):
    """Supported intraday and daily chart timeframes (Section 6)."""

    M1 = "1m"
    M3 = "3m"
    M5 = "5m"
    M15 = "15m"
    M30 = "30m"
    H1 = "1h"
    D1 = "1d"

    @property
    def seconds(self) -> int:
        mapping = {
            Timeframe.M1: 60,
            Timeframe.M3: 180,
            Timeframe.M5: 300,
            Timeframe.M15: 900,
            Timeframe.M30: 1800,
            Timeframe.H1: 3600,
            Timeframe.D1: 86400,
        }
        return mapping[self]


class InstrumentMetadata(BaseModel):
    """Canonical instrument descriptor."""

    symbol: str
    display_name: str
    exchange: str
    region: MarketRegion
    asset_class: Literal["INDEX", "EQUITY", "VOLATILITY", "FUTURES"] = "INDEX"
    category: AdapterCategory
    verification_url: Optional[str] = None
    provider_symbols: Dict[str, str] = Field(default_factory=dict)


class NormalizedQuote(BaseModel):
    """Common normalized quote format used across dashboard, engines, and UI."""

    symbol: str
    display_name: str
    exchange: str
    region: MarketRegion
    asset_class: Literal["INDEX", "EQUITY", "VOLATILITY", "FUTURES"] = "INDEX"

    last_price: Optional[float] = None
    previous_close: Optional[float] = None
    open_price: Optional[float] = None
    high_price: Optional[float] = None
    low_price: Optional[float] = None
    change: Optional[float] = None
    change_percent: Optional[float] = None

    volume: Optional[float] = None
    volume_is_proxy: bool = False
    volume_source_note: Optional[str] = None
    turnover: Optional[float] = None

    week_52_high: Optional[float] = None
    week_52_low: Optional[float] = None
    pe: Optional[float] = None
    pb: Optional[float] = None
    dividend_yield: Optional[float] = None

    direction: Literal["BULLISH", "BEARISH", "NEUTRAL", "UNKNOWN"] = "UNKNOWN"
    status: DataStatus = DataStatus.DATA_UNAVAILABLE
    session_status: MarketSessionStatus = MarketSessionStatus.CLOSED
    is_simulated: bool = False
    data_delay_seconds: Optional[int] = None
    provider: str = "unconfigured"
    verification_url: Optional[str] = None
    timestamp: Optional[datetime] = None
    missing_reason: Optional[str] = None


class NormalizedCandle(BaseModel):
    """Normalized OHLCV bar with UTC epoch seconds timestamp."""

    timestamp: int
    open: float
    high: float
    low: float
    close: float
    volume: float = 0.0
    is_closed: bool = True


class NormalizedCandleSeries(BaseModel):
    """Normalized historical/intraday candle series with provenance & validation metadata."""

    symbol: str
    exchange: str
    timeframe: Timeframe
    provider: str
    status: DataStatus
    session_status: MarketSessionStatus
    is_simulated: bool = False
    volume_is_proxy: bool = False
    volume_source_note: Optional[str] = None
    candles: List[NormalizedCandle] = Field(default_factory=list)
    last_updated: Optional[datetime] = None
    data_delay_seconds: Optional[int] = None
    validation_warnings: List[str] = Field(default_factory=list)
    missing_reason: Optional[str] = None


class MarketBreadthData(BaseModel):
    """Exchange market breadth statistics."""

    exchange: str
    advances: Optional[int] = None
    declines: Optional[int] = None
    unchanged: Optional[int] = None
    ad_ratio: Optional[float] = None
    turnover: Optional[float] = None
    total_volume: Optional[float] = None
    status: DataStatus = DataStatus.DATA_UNAVAILABLE
    provider: str = "unconfigured"
    is_simulated: bool = False
    timestamp: Optional[datetime] = None
    missing_reason: Optional[str] = None
    tracked_advances: Optional[int] = None
    tracked_declines: Optional[int] = None
    tracked_count: Optional[int] = None


class DataSourceHealth(BaseModel):
    """Centralized Data Source Management health record (Section 3.6)."""

    adapter_id: str
    provider_name: str
    category: AdapterCategory
    configured: bool
    enabled: bool = True
    connection_status: Literal["CONNECTED", "DEGRADED", "DISCONNECTED", "UNCONFIGURED"]
    api_health: Literal["HEALTHY", "DEGRADED", "DOWN", "UNCONFIGURED"]
    data_status: DataStatus
    market_session: MarketSessionStatus
    last_successful_update: Optional[datetime] = None
    data_delay_seconds: Optional[int] = None
    error_status: Optional[str] = None
    missing_requirements: List[str] = Field(default_factory=list)
    rate_limit_remaining: Optional[int] = None
