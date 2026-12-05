"""ORM models for configuration, provider state, and platform persistence."""

from datetime import datetime, timezone

from sqlalchemy import Boolean, DateTime, Integer, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class DataSourcePreference(Base):
    """Persisted user preferences for market data providers (no secrets stored)."""

    __tablename__ = "data_source_preferences"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    adapter_id: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    preferred_provider: Mapped[str] = mapped_column(String(64), default="", nullable=False)
    poll_interval_seconds: Mapped[int] = mapped_column(Integer, default=15, nullable=False)
    notes: Mapped[str] = mapped_column(Text, default="", nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )


class UserSetting(Base):
    """Persisted JSON user settings (chart overlays, weights, risk limits)."""

    __tablename__ = "user_settings"

    key: Mapped[str] = mapped_column(String(128), primary_key=True)
    value_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )


class WatchlistModel(Base):
    """Persisted named watchlist containing canonical instrument symbols (Section 17)."""

    __tablename__ = "watchlists"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(80), unique=True, nullable=False)
    symbols_json: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
    )


class AlertRuleModel(Base):
    """Persisted watchlist alert rule with deduplication tracking (Section 17)."""

    __tablename__ = "alert_rules"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    watchlist_id: Mapped[int] = mapped_column(Integer, nullable=False)
    symbol: Mapped[str] = mapped_column(String(40), nullable=False)
    timeframe: Mapped[str] = mapped_column(String(10), default="5m", nullable=False)
    condition_type: Mapped[str] = mapped_column(String(40), nullable=False)
    threshold_value: Mapped[float | None] = mapped_column(nullable=True)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    last_triggered_event_key: Mapped[str] = mapped_column(String(160), default="", nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
    )


class PaperTradeModel(Base):
    """Persisted paper trading positions & trade journal entries (Section 18)."""

    __tablename__ = "paper_trades"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    symbol: Mapped[str] = mapped_column(String(40), nullable=False)
    exchange: Mapped[str] = mapped_column(String(16), default="NSE", nullable=False)
    side: Mapped[str] = mapped_column(String(8), nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    requested_entry_price: Mapped[float] = mapped_column(nullable=False)
    entry_price: Mapped[float] = mapped_column(nullable=False)
    exit_price: Mapped[float | None] = mapped_column(nullable=True)
    stop_loss: Mapped[float] = mapped_column(nullable=False)
    target: Mapped[float] = mapped_column(nullable=False)
    slippage_bps: Mapped[float] = mapped_column(default=2.0, nullable=False)
    status: Mapped[str] = mapped_column(String(16), default="OPEN", nullable=False)
    gross_pnl: Mapped[float] = mapped_column(default=0.0, nullable=False)
    charges: Mapped[float] = mapped_column(default=0.0, nullable=False)
    net_pnl: Mapped[float] = mapped_column(default=0.0, nullable=False)
    strategy: Mapped[str] = mapped_column(String(80), default="SMC + Liquidity", nullable=False)
    trade_reason: Mapped[str] = mapped_column(Text, default="", nullable=False)
    screenshot_ref: Mapped[str] = mapped_column(Text, default="", nullable=False)
    notes: Mapped[str] = mapped_column(Text, default="", nullable=False)
    opened_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
    )
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
