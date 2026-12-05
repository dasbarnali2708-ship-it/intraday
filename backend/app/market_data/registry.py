"""Centralized Data Source Management & unified routing registry (Section 3.6)."""

import asyncio
from datetime import datetime, timezone
from typing import Dict, List, Optional

from app.core.config import Settings
from app.market_data.adapters.base import BaseMarketDataAdapter
from app.market_data.adapters.broker import BrokerApiAdapter
from app.market_data.adapters.gift_nifty import GiftNiftyAdapter
from app.market_data.adapters.global_markets import GlobalMarketsAdapter
from app.market_data.adapters.india_vix import IndiaVixAdapter
from app.market_data.adapters.nse_bse import NseBseAdapter
from app.market_data.adapters.public_feed import PublicMarketFeedAdapter
from app.market_data.demo_provider import build_demo_breadth, build_demo_candles, build_demo_quote
from app.market_data.instruments import INSTRUMENT_CATALOG, get_instrument
from app.market_data.schemas import (
    AdapterCategory,
    DataSourceHealth,
    DataStatus,
    MarketBreadthData,
    NormalizedCandleSeries,
    NormalizedQuote,
    Timeframe,
)


class DataSourceRegistry:
    """Single source of truth for market data adapters, health monitoring, and routing."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.demo_mode_active: bool = bool(settings.ALLOW_DEMO_DATA)
        self.state_version: int = 0
        self.public_feed = PublicMarketFeedAdapter(settings)
        self.broker = BrokerApiAdapter(settings)
        self.nse_bse = NseBseAdapter(settings, broker_adapter=self.broker)
        self.global_markets = GlobalMarketsAdapter(settings)
        self.gift_nifty = GiftNiftyAdapter(settings)
        self.india_vix = IndiaVixAdapter(settings, nse_bse_adapter=self.nse_bse)

        self._adapters: Dict[str, BaseMarketDataAdapter] = {
            self.nse_bse.adapter_id: self.nse_bse,
            self.broker.adapter_id: self.broker,
            self.global_markets.adapter_id: self.global_markets,
            self.gift_nifty.adapter_id: self.gift_nifty,
            self.india_vix.adapter_id: self.india_vix,
        }
        self._category_map: Dict[AdapterCategory, BaseMarketDataAdapter] = {
            AdapterCategory.NSE_BSE: self.nse_bse,
            AdapterCategory.BROKER: self.broker,
            AdapterCategory.GLOBAL: self.global_markets,
            AdapterCategory.GIFT_NIFTY: self.gift_nifty,
            AdapterCategory.INDIA_VIX: self.india_vix,
        }

    def list_adapters(self) -> List[BaseMarketDataAdapter]:
        return list(self._adapters.values())

    def get_adapter(self, adapter_id: str) -> Optional[BaseMarketDataAdapter]:
        return self._adapters.get(adapter_id)

    def bump_version(self) -> None:
        self.state_version += 1

    def set_adapter_enabled(self, adapter_id: str, enabled: bool) -> Optional[DataSourceHealth]:
        adapter = self._adapters.get(adapter_id)
        if not adapter:
            return None
        adapter.enabled = enabled
        self.bump_version()
        return adapter.health()

    def get_all_health(self) -> List[DataSourceHealth]:
        return [adapter.health() for adapter in self._adapters.values()]

    def resolve_adapter_for_symbol(self, symbol: str) -> BaseMarketDataAdapter:
        meta = get_instrument(symbol)
        if not meta:
            return self.nse_bse
        return self._category_map.get(meta.category, self.nse_bse)

    async def get_quote(self, symbol: str) -> NormalizedQuote:
        adapter = self.resolve_adapter_for_symbol(symbol)
        if not adapter.enabled:
            return adapter.unavailable_quote(symbol, f"Adapter '{adapter.adapter_id}' is disabled by user setting.")
        quote = await adapter.fetch_quote(symbol)
        if quote.last_price is None and self.settings.ENABLE_PUBLIC_MARKET_FEED:
            pub_quote = await self.public_feed.fetch_quote(symbol)
            if pub_quote is not None:
                return pub_quote
        if quote.last_price is None and self.demo_mode_active:
            return build_demo_quote(symbol)
        return quote

    async def get_quotes(self, symbols: Optional[List[str]] = None) -> List[NormalizedQuote]:
        targets = symbols or [item.symbol for item in INSTRUMENT_CATALOG]
        return list(await asyncio.gather(*(self.get_quote(sym) for sym in targets)))

    async def get_candles(
        self,
        symbol: str,
        timeframe: Timeframe,
        limit: int = 200,
    ) -> NormalizedCandleSeries:
        adapter = self.resolve_adapter_for_symbol(symbol)
        if not adapter.enabled:
            return adapter.unavailable_candles(
                symbol,
                timeframe,
                f"Adapter '{adapter.adapter_id}' is disabled by user setting.",
            )
        series = await adapter.fetch_candles(symbol, timeframe, limit=limit)
        if not series.candles and self.settings.ENABLE_PUBLIC_MARKET_FEED:
            pub_series = await self.public_feed.fetch_candles(symbol, timeframe, limit=limit)
            if pub_series is not None:
                return pub_series
        if not series.candles and self.demo_mode_active:
            return build_demo_candles(symbol, timeframe, limit=limit)
        return series

    async def get_breadth(self, exchange: str = "NSE") -> MarketBreadthData:
        if not self.nse_bse.enabled:
            return MarketBreadthData(
                exchange=exchange.upper(),
                status=DataStatus.DATA_UNAVAILABLE,
                provider=self.nse_bse.provider_name,
                timestamp=datetime.now(timezone.utc),
                missing_reason="NSE/BSE adapter is disabled.",
            )
        breadth = await self.nse_bse.fetch_breadth(exchange)
        if breadth.advances is None and self.demo_mode_active:
            return build_demo_breadth(exchange)
        return breadth
