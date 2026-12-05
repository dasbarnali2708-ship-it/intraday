import type {
  AlertConditionType,
  AlertRule,
  BacktestResponse,
  BacktestStrategyId,
  BseOverview,
  ChargeSchedule,
  ChartAnalysisResponse,
  ChartIndicatorParams,
  ChartPreferences,
  DashboardSnapshot,
  DataSourceHealth,
  DirectionEngineConfig,
  DirectionFactorConfig,
  GiftNiftyAnalysis,
  GlobalMarketsOverview,
  HealthResponse,
  IndiaVixAnalysis,
  InstrumentMetadata,
  MarketDirectionReport,
  NormalizedCandle,
  NseOverview,
  PaperPerformanceStats,
  PaperTrade,
  PreMarketBriefing,
  RiskCalculationResult,
  RiskLimitsConfig,
  ScannerFilterCriteria,
  ScannerResponse,
  SetupRuleConfig,
  Timeframe,
  TradeSetup,
  TriggeredAlert,
  Watchlist,
} from "../types/market";

const API_BASE = (import.meta.env.VITE_API_BASE_URL ?? "").replace(/\/+$/, "");

async function fetchJson<T>(url: string, init?: RequestInit): Promise<T> {
  const fullUrl = API_BASE && url.startsWith("/") ? `${API_BASE}${url}` : url;
  const resp = await fetch(fullUrl, {
    headers: { "Content-Type": "application/json", ...(init?.headers ?? {}) },
    ...init,
  });
  if (!resp.ok) {
    const text = await resp.text();
    throw new Error(`HTTP ${resp.status}: ${text || resp.statusText}`);
  }
  return (await resp.json()) as T;
}

export const apiClient = {
  getHealth: () => fetchJson<HealthResponse>("/api/health"),
  getSources: () => fetchJson<DataSourceHealth[]>("/api/sources"),
  toggleSource: (adapterId: string, enabled: boolean) =>
    fetchJson<DataSourceHealth>(`/api/sources/${encodeURIComponent(adapterId)}`, {
      method: "PATCH",
      body: JSON.stringify({ enabled }),
    }),
  setDemoMode: (enabled: boolean) =>
    fetchJson<{ demo_mode_active: boolean }>("/api/sources/demo-mode", {
      method: "POST",
      body: JSON.stringify({ enabled }),
    }),
  getDashboard: () => fetchJson<DashboardSnapshot>("/api/market/dashboard"),
  getGlobalMarkets: () => fetchJson<GlobalMarketsOverview>("/api/market/global"),
  getNseOverview: () => fetchJson<NseOverview>("/api/market/nse"),
  getBseOverview: () => fetchJson<BseOverview>("/api/market/bse"),
  getGiftNifty: () => fetchJson<GiftNiftyAnalysis>("/api/market/gift-nifty"),
  getIndiaVix: () => fetchJson<IndiaVixAnalysis>("/api/market/india-vix"),
  getSessions: () => fetchJson<{ timestamp_utc: string; sessions: Record<string, string> }>("/api/market/sessions"),
  getDirectionConfig: () => fetchJson<DirectionEngineConfig>("/api/direction/config"),
  updateDirectionConfig: (factors: DirectionFactorConfig[], minActiveWeightPct?: number) =>
    fetchJson<DirectionEngineConfig>("/api/direction/config", {
      method: "PUT",
      body: JSON.stringify({
        factors,
        ...(minActiveWeightPct !== undefined ? { min_active_weight_pct: minActiveWeightPct } : {}),
      }),
    }),
  resetDirectionConfig: () =>
    fetchJson<DirectionEngineConfig>("/api/direction/config/reset", { method: "POST" }),
  evaluateDirection: () => fetchJson<MarketDirectionReport>("/api/direction/evaluate"),
  getPreMarket: () => fetchJson<PreMarketBriefing>("/api/direction/pre-market"),
  getInstruments: () => fetchJson<InstrumentMetadata[]>("/api/market/instruments"),
  getChartAnalysis: (symbol: string, timeframe: Timeframe, params: ChartIndicatorParams) => {
    const q = new URLSearchParams({
      timeframe,
      ema_fast: String(params.ema_fast_period),
      ema_mid: String(params.ema_mid_period),
      ema_trend: String(params.ema_trend_period),
      rsi_period: String(params.rsi_period),
      rsi_overbought: String(params.rsi_overbought),
      rsi_oversold: String(params.rsi_oversold),
    });
    return fetchJson<ChartAnalysisResponse>(`/api/analysis/chart/${encodeURIComponent(symbol)}?${q.toString()}`);
  },
  computeChartFromCandles: (payload: {
    symbol: string;
    exchange: string;
    timeframe: Timeframe;
    candles: NormalizedCandle[];
    is_simulated: boolean;
    params: ChartIndicatorParams;
  }) =>
    fetchJson<ChartAnalysisResponse>("/api/analysis/chart/compute", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  getChartPreferences: () => fetchJson<ChartPreferences>("/api/settings/chart"),
  saveChartPreferences: (prefs: ChartPreferences) =>
    fetchJson<ChartPreferences>("/api/settings/chart", {
      method: "PUT",
      body: JSON.stringify(prefs),
    }),
  runScanner: (filters: ScannerFilterCriteria) =>
    fetchJson<ScannerResponse>("/api/scanner/scan", {
      method: "POST",
      body: JSON.stringify({ filters }),
    }),
  evaluateTradeSetup: (payload: {
    symbol: string;
    exchange: string;
    timeframe: Timeframe;
    rules: SetupRuleConfig;
    candles?: NormalizedCandle[];
  }) =>
    fetchJson<TradeSetup>("/api/setups/evaluate", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  listWatchlists: () => fetchJson<Watchlist[]>("/api/watchlists"),
  createWatchlist: (name: string, symbols: string[]) =>
    fetchJson<Watchlist>("/api/watchlists", {
      method: "POST",
      body: JSON.stringify({ name, symbols }),
    }),
  updateWatchlist: (id: number, symbols: string[]) =>
    fetchJson<Watchlist>(`/api/watchlists/${id}`, {
      method: "PUT",
      body: JSON.stringify({ symbols }),
    }),
  deleteWatchlist: (id: number) =>
    fetchJson<{ deleted: number }>(`/api/watchlists/${id}`, { method: "DELETE" }),
  listAlertRules: () => fetchJson<AlertRule[]>("/api/watchlists/alerts"),
  createAlertRule: (payload: {
    watchlist_id: number;
    symbol: string;
    timeframe: Timeframe;
    condition_type: AlertConditionType;
    threshold_value: number | null;
  }) =>
    fetchJson<AlertRule>("/api/watchlists/alerts", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  deleteAlertRule: (ruleId: number) =>
    fetchJson<{ deleted: number }>(`/api/watchlists/alerts/${ruleId}`, { method: "DELETE" }),
  evaluateAlerts: () =>
    fetchJson<TriggeredAlert[]>("/api/watchlists/alerts/evaluate", {
      method: "POST",
      body: JSON.stringify({}),
    }),
  getChargeSchedule: () => fetchJson<ChargeSchedule>("/api/risk/charges"),
  updateChargeSchedule: (schedule: ChargeSchedule) =>
    fetchJson<ChargeSchedule>("/api/risk/charges", { method: "PUT", body: JSON.stringify(schedule) }),
  getRiskLimits: () => fetchJson<RiskLimitsConfig>("/api/risk/limits"),
  updateRiskLimits: (limits: RiskLimitsConfig) =>
    fetchJson<RiskLimitsConfig>("/api/risk/limits", { method: "PUT", body: JSON.stringify(limits) }),
  calculateRisk: (payload: {
    capital: number;
    risk_percent: number;
    entry_price: number;
    stop_loss: number;
    target: number;
    quantity?: number | null;
    exchange: "NSE" | "BSE";
    side: "BUY" | "SELL";
  }) => fetchJson<RiskCalculationResult>("/api/risk/calculate", { method: "POST", body: JSON.stringify(payload) }),
  listPaperTrades: () => fetchJson<PaperTrade[]>("/api/paper/trades"),
  placePaperOrder: (payload: {
    symbol: string;
    exchange: "NSE" | "BSE";
    side: "BUY" | "SELL";
    quantity: number;
    entry_price: number;
    stop_loss: number;
    target: number;
    slippage_bps?: number;
    strategy: string;
    trade_reason: string;
    screenshot_ref: string;
    notes: string;
  }) => fetchJson<PaperTrade>("/api/paper/orders", { method: "POST", body: JSON.stringify(payload) }),
  closePaperOrder: (tradeId: number, exit_price: number, notes?: string) =>
    fetchJson<PaperTrade>(`/api/paper/orders/${tradeId}/close`, {
      method: "POST",
      body: JSON.stringify({ exit_price, notes }),
    }),
  updateJournalEntry: (
    tradeId: number,
    payload: { strategy?: string; trade_reason?: string; screenshot_ref?: string; notes?: string }
  ) =>
    fetchJson<PaperTrade>(`/api/paper/trades/${tradeId}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  getPaperStats: () => fetchJson<PaperPerformanceStats>("/api/paper/stats"),
  runBacktest: (payload: {
    symbol: string;
    exchange: "NSE" | "BSE";
    timeframe: Timeframe;
    strategy: BacktestStrategyId;
    use_ema_200_filter: boolean;
    initial_capital: number;
    risk_percent_per_trade: number;
    stop_loss_pct: number;
    risk_reward_ratio: number;
    slippage_bps: number;
    out_of_sample_split_pct: number;
    candles?: NormalizedCandle[];
  }) => fetchJson<BacktestResponse>("/api/backtest/run", { method: "POST", body: JSON.stringify(payload) }),
};

export function createMarketWebSocketUrl(): string {
  if (API_BASE) {
    const wsBase = API_BASE.replace(/^https:/i, "wss:").replace(/^http:/i, "ws:");
    return `${wsBase}/api/market/ws/quotes`;
  }
  const proto = window.location.protocol === "https:" ? "wss:" : "ws:";
  return `${proto}//${window.location.host}/api/market/ws/quotes`;
}
