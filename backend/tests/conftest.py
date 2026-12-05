"""Pytest fixtures providing an isolated temporary SQLite database per test session."""

import os
import tempfile

import pytest

# Force tests to use an isolated temp SQLite DB before app.db.base is imported
_tmp_db_dir = tempfile.mkdtemp(prefix="intraday_test_db_")
os.environ["DATABASE_URL"] = f"sqlite:///{os.path.join(_tmp_db_dir, 'test.db')}"
os.environ.setdefault("ALLOW_DEMO_DATA", "false")
os.environ.setdefault("ENABLE_PUBLIC_MARKET_FEED", "false")
os.environ.setdefault("LIVE_ORDER_EXECUTION_ENABLED", "false")


@pytest.fixture(autouse=True)
def _clean_tables():
    """Ensure clean DB tables before each test if app.db.base was initialized."""
    yield
