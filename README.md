# Indian Intraday Trading Intelligence Platform

Institutional-grade NSE + BSE + Global Markets intraday analysis terminal built with **FastAPI**, **SQLAlchemy**, **React**, **TypeScript**, **Tailwind CSS**, and **TradingView Lightweight Charts**.

## Key Capabilities

1. **Centralized Market Data Infrastructure (`backend/app/market_data/`):**
   - Normalized `NormalizedQuote`, `NormalizedCandleSeries`, `MarketBreadthData`, and `DataSourceHealth` schemas.
   - Separate authorized adapters for **NSE/BSE feeds**, **Broker APIs** (Kite Connect, DhanHQ v2, Upstox v2), **Global Markets** (Twelve Data, Finnhub, Alpha Vantage), **GIFT NIFTY**, and **India VIX**.
   - Strict data honesty: unconfigured providers report `DATA UNAVAILABLE` with missing requirements and never fabricate live prices or scrape websites.
   - IST/US/Asia/Europe session & 2026 Indian holiday calendar, candle deduplication, timestamp boundary alignment, and token-bucket rate limiting.
2. **Institutional Dashboard (`frontend/src/views/`):**
   - 15-section dark-mode terminal covering Dashboard (18 components), Global Markets, Market Analysis, NSE, BSE, GIFT NIFTY, Stock Scanner, Charts, Trading Signals, Watchlist, Risk Management, Paper Trading, Trade Journal, Backtesting, and Settings.
3. **Market Direction Confirmation Engine (`backend/app/market_direction/`):**
   - 9-step weighted confirmation score (`0–100`) across Global, Asian, India VIX, GIFT NIFTY, NIFTY 50, SENSEX, Breadth, Intraday Price Action, and SMC Structure with ON/OFF weight normalization, conflict/delay/missing warnings, and separate Pre-Market briefing.
4. **Unified Chart, Indicator, SMC & Liquidity Engine (`backend/app/analysis/`):**
   - Single `lightweight-charts` instance (`1m`, `3m`, `5m`, `15m`, `30m`, `1h`, `1d`) with causal **EMA (9/15/200)**, **Wilder RSI (14 + divergences)**, **Volume & Breakout Analysis**, **Merged Auto Support/Resistance + PDH/PDL + Floor Pivots**.
   - Non-repainting **SMC Engine** (confirmed HH/HL/LH/LL, close-confirmed BOS & potential/confirmed CHoCH, Order Blocks with causal mitigation, 3-candle FVGs with fill tracking, Premium/Discount 50% equilibrium).
   - **Liquidity Sweep Engine** (BSL, SSL, Equal Highs/Lows, PDH/PDL, Intraday Opening-Range High/Low, `CONFIRMED` / `POTENTIAL` / `FAILED` sweeps, deduplicated alerts) + Combined SMC + Technical side panel.
5. **Stock Scanner, Trade Setups & Multi-Watchlist (`backend/app/scanner/`, `setups/`, `routes_watchlist.py`):**
   - Scanner and Trade Setup Engine (`BUY` / `SELL` / `NO_TRADE`) reuse the exact same shared analysis pipeline.
6. **Risk Management, Paper Trading, Journal & Backtesting (`risk/`, `paper_trading/`, `backtesting/`):**
   - Position sizing, configurable NSE/BSE brokerage & statutory charges, realistic paper trading (`LIVE_ORDER_EXECUTION_ENABLED=false`), trade journal analytics, and non-look-ahead bar-by-bar backtesting with out-of-sample split.

## Quick Start

### One-Click Run Shortcut (Windows)
Double-click [`start.bat`](start.bat) (or right-click -> Send to Desktop as a shortcut) to launch both the FastAPI backend (`127.0.0.1:8000`) and Vite frontend (`127.0.0.1:5173`) and open the platform in your browser. Alternatively, run `.\start.ps1` in PowerShell.

### 1. Configure Backend Environment
Copy `.env.example` to `.env` and populate authorized market data/broker keys (backend-only):

```powershell
Copy-Item .env.example .env
```

### 2. Run Backend (FastAPI + WebSocket)
```powershell
cd backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

### 3. Run Frontend (Vite + React)
```powershell
cd frontend
npm.cmd run dev
```

### 4. Run Automated Verification
```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest -v

cd ..\frontend
npm.cmd run build
```
