"""Base interface and shared health/error tracking for market data adapters."""

from abc import ABC, abstractmethod
from datetime import datetime, timezone
from typing import List, Optional

import httpx

from app.core.config import Settings
from app.market_data.cache import TokenBucketRateLimiter, TTLCache
from app.market_data.instruments import get_instrument
from app.market_data.schemas import (
    AdapterCategory,
    DataSourceHealth,
    DataStatus,
    InstrumentMetadata,
    MarketBreadthData,
    MarketRegion,
    MarketSessionStatus,
    NormalizedCandleSeries,
    NormalizedQuote,
    Timeframe,
)
from app.market_data.sessions import get_exchange_session_status


class BaseMarketDataAdapter(ABC):
    """Abstract base class for all authorized market data adapters."""

    adapter_id: str
    provider_name: str
    category: AdapterCategory

    def __init__(
        self,
        settings: Settings,
        rate_capacity: int = 30,
        refill_per_second: float = 1.0,
    ) -> None:
        self.settings = settings
        self.cache = TTLCache(default_ttl_seconds=settings.MARKET_CACHE_TTL_SECONDS)
        self.rate_limiter = TokenBucketRateLimiter(
            provider=self.provider_name,
            capacity=rate_capacity,
            refill_per_second=refill_per_second,
        )
        self.enabled: bool = True
        self.last_successful_update: Optional[datetime] = None
        self.last_error: Optional[str] = None
        self.last_delay_seconds: Optional[int] = None
        self.last_data_status: DataStatus = DataStatus.DATA_UNAVAILABLE

    @abstractmethod
    def is_configured(self) -> bool:
        """Return True when required authorized API credentials/endpoints exist."""

    @abstractmethod
    def missing_requirements(self) -> List[str]:
        """Describe missing credentials or configuration required for live connectivity."""

    @abstractmethod
    def default_exchange(self) -> str:
        """Primary exchange used to derive market session status for health checks."""

    @abstractmethod
    async def fetch_quote(self, symbol: str) -> NormalizedQuote:
        """Fetch a single normalized quote."""

    @abstractmethod
    async def fetch_candles(
        self,
        symbol: str,
        timeframe: Timeframe,
        limit: int = 200,
    ) -> NormalizedCandleSeries:
        """Fetch normalized historical/intraday candles."""

    async def fetch_breadth(self, exchange: str) -> Optional[MarketBreadthData]:
        """Optional exchange breadth fetch."""
        return None

    def _http_client(self, headers: Optional[dict] = None) -> httpx.AsyncClient:
        return httpx.AsyncClient(
            timeout=self.settings.HTTP_TIMEOUT_SECONDS,
            headers=headers or {},
        )

    def mark_success(self, status: DataStatus, delay_seconds: Optional[int] = None) -> None:
        self.last_successful_update = datetime.now(timezone.utc)
        self.last_error = None
        self.last_delay_seconds = delay_seconds
        self.last_data_status = status

    def mark_error(self, message: str) -> None:
        self.last_error = message
        self.last_data_status = DataStatus.DATA_UNAVAILABLE

    def health(self) -> DataSourceHealth:
        configured = self.is_configured()
        session = get_exchange_session_status(self.default_exchange())
        if not configured:
            return DataSourceHealth(
                adapter_id=self.adapter_id,
                provider_name=self.provider_name,
                category=self.category,
                configured=False,
                enabled=self.enabled,
                connection_status="UNCONFIGURED",
                api_health="UNCONFIGURED",
                data_status=DataStatus.DATA_UNAVAILABLE,
                market_session=session,
                last_successful_update=None,
                data_delay_seconds=None,
                error_status=None,
                missing_requirements=self.missing_requirements(),
                rate_limit_remaining=self.rate_limiter.remaining,
            )

        if self.last_error:
            conn_status = "DEGRADED" if self.last_successful_update else "DISCONNECTED"
            api_health = "DEGRADED" if self.last_successful_update else "DOWN"
        elif self.last_successful_update:
            conn_status = "CONNECTED"
            api_health = "HEALTHY"
        else:
            conn_status = "CONNECTED"
            api_health = "HEALTHY"

        data_status = self.last_data_status
        if session in (MarketSessionStatus.CLOSED, MarketSessionStatus.HOLIDAY) and self.last_error is None:
            data_status = DataStatus.MARKET_CLOSED

        return DataSourceHealth(
            adapter_id=self.adapter_id,
            provider_name=self.provider_name,
            category=self.category,
            configured=True,
            enabled=self.enabled,
            connection_status=conn_status,
            api_health=api_health,
            data_status=data_status,
            market_session=session,
            last_successful_update=self.last_successful_update,
            data_delay_seconds=self.last_delay_seconds,
            error_status=self.last_error,
            missing_requirements=[],
            rate_limit_remaining=self.rate_limiter.remaining,
        )

    def unavailable_quote(self, symbol: str, reason: str) -> NormalizedQuote:
        meta: Optional[InstrumentMetadata] = get_instrument(symbol)
        exchange = meta.exchange if meta else self.default_exchange()
        session = get_exchange_session_status(exchange)
        return NormalizedQuote(
            symbol=meta.symbol if meta else symbol.upper(),
            display_name=meta.display_name if meta else symbol.upper(),
            exchange=exchange,
            region=meta.region if meta else MarketRegion.INDIA_NSE,
            asset_class=meta.asset_class if meta else "INDEX",
            status=DataStatus.DATA_UNAVAILABLE,
            session_status=session,
            is_simulated=False,
            provider=self.provider_name,
            verification_url=meta.verification_url if meta else None,
            timestamp=None,
            missing_reason=reason,
        )

    def unavailable_candles(
        self,
        symbol: str,
        timeframe: Timeframe,
        reason: str,
    ) -> NormalizedCandleSeries:
        meta: Optional[InstrumentMetadata] = get_instrument(symbol)
        exchange = meta.exchange if meta else self.default_exchange()
        session = get_exchange_session_status(exchange)
        return NormalizedCandleSeries(
            symbol=meta.symbol if meta else symbol.upper(),
            exchange=exchange,
            timeframe=timeframe,
            provider=self.provider_name,
            status=DataStatus.DATA_UNAVAILABLE,
            session_status=session,
            is_simulated=False,
            candles=[],
            last_updated=None,
            missing_reason=reason,
        )
