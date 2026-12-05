"""Core backend configuration and security boundaries."""

from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

_ROOT_ENV = Path(__file__).resolve().parents[3] / ".env"


class Settings(BaseSettings):
    """Application settings loaded from environment variables or .env."""

    model_config = SettingsConfigDict(
        env_file=(str(_ROOT_ENV), ".env"),
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )

    APP_NAME: str = "Indian Intraday Trading Intelligence Platform"
    APP_VERSION: str = "0.2.0"
    APP_ENV: str = "development"
    APP_HOST: str = "127.0.0.1"
    APP_PORT: int = 8000
    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173"
    CORS_ORIGIN_REGEX: str = r"^https://[a-z0-9-]+\.(onrender\.com|netlify\.app)$"

    # Database: PostgreSQL URI or local SQLite fallback
    DATABASE_URL: str = "sqlite:///./intraday_platform.db"
    REDIS_URL: str = ""

    # Compliance & Data Honesty Guards
    ALLOW_DEMO_DATA: bool = False
    ENABLE_PUBLIC_MARKET_FEED: bool = True
    LIVE_ORDER_EXECUTION_ENABLED: bool = False

    # Authorized Indian Broker / Exchange Feed Credentials (Backend Only)
    KITE_API_KEY: str = Field(default="", repr=False)
    KITE_API_SECRET: str = Field(default="", repr=False)
    KITE_ACCESS_TOKEN: str = Field(default="", repr=False)

    DHAN_CLIENT_ID: str = Field(default="", repr=False)
    DHAN_ACCESS_TOKEN: str = Field(default="", repr=False)

    UPSTOX_API_KEY: str = Field(default="", repr=False)
    UPSTOX_ACCESS_TOKEN: str = Field(default="", repr=False)

    NSE_BSE_FEED_BASE_URL: str = ""
    NSE_BSE_FEED_API_KEY: str = Field(default="", repr=False)

    GIFT_NIFTY_FEED_BASE_URL: str = ""
    GIFT_NIFTY_FEED_API_KEY: str = Field(default="", repr=False)

    # Authorized Global Market Data Providers (Backend Only)
    TWELVE_DATA_API_KEY: str = Field(default="", repr=False)
    FINNHUB_API_KEY: str = Field(default="", repr=False)
    ALPHA_VANTAGE_API_KEY: str = Field(default="", repr=False)

    # Rate limiting & Caching
    MARKET_CACHE_TTL_SECONDS: int = 15
    HTTP_TIMEOUT_SECONDS: float = 10.0

    @property
    def cors_origin_list(self) -> List[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
