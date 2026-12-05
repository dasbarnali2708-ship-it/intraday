export type DataStatus =
  | "LIVE DATA"
  | "DELAYED DATA"
  | "DEMO DATA"
  | "MARKET CLOSED"
  | "DATA UNAVAILABLE";

export type MarketSessionStatus =
  | "PRE_OPEN"
  | "LIVE"
  | "POST_CLOSE"
  | "CLOSED"
  | "HOLIDAY";

export type MarketRegion =
  | "INDIA_NSE"
  | "INDIA_BSE"
  | "INDIA_GIFT"
  | "US"
  | "ASIA"
  | "EUROPE";

export type GlobalSentiment = "POSITIVE" | "NEGATIVE" | "MIXED" | "UNAVAILABLE";

export type NavTabId =
  | "dashboard"
  | "global-markets"
  | "market-analysis"
  | "nse"
  | "bse"
  | "gift-nifty"
  | "stock-scanner"
  | "charts"
  | "trading-signals"
  | "watchlist"
  | "risk-management"
  | "paper-trading"
  | "trade-journal"
  | "backtesting"
  | "settings";

export interface NormalizedQuote {
  symbol: string;
  display_name: string;
  exchange: string;
  region: MarketRegion;
  asset_class: "INDEX" | "EQUITY" | "VOLATILITY" | "FUTURES";
  last_price: number | null;
  previous_close: number | null;
  open_price: number | null;
  high_price: number | null;
  low_price: number | null;
  change: number | null;
  change_percent: number | null;
  volume: number | null;
  volume_is_proxy: boolean;
  volume_source_note: string | null;
  turnover: number | null;
  week_52_high: number | null;
  week_52_low: number | null;
  pe: number | null;
  pb: number | null;
  dividend_yield: number | null;
  direction: "BULLISH" | "BEARISH" | "NEUTRAL" | "UNKNOWN";
  status: DataStatus;
  session_status: MarketSessionStatus;
  is_simulated: boolean;
  data_delay_seconds: number | null;
  provider: string;
  verification_url: string | null;
  timestamp: string | null;
  missing_reason: string | null;
}

export interface MarketBreadthData {
  exchange: string;
  advances: number | null;
  declines: number | null;
  unchanged: number | null;
  ad_ratio: number | null;
  turnover: number | null;
  total_volume: number | null;
  status: DataStatus;
  provider: string;
  is_simulated: boolean;
  timestamp: string | null;
  missing_reason: string | null;
  tracked_advances?: number | null;
  tracked_declines?: number | null;
  tracked_count?: number | null;
}

export interface DataSourceHealth {
  adapter_id: string;
  provider_name: string;
  category: "NSE_BSE" | "BROKER" | "GLOBAL" | "GIFT_NIFTY" | "INDIA_VIX";
  configured: boolean;
  enabled: boolean;
  connection_status: "CONNECTED" | "DEGRADED" | "DISCONNECTED" | "UNCONFIGURED";
  api_health: "HEALTHY" | "DEGRADED" | "DOWN" | "UNCONFIGURED";
  data_status: DataStatus;
  market_session: MarketSessionStatus;
  last_successful_update: string | null;
  data_delay_seconds: number | null;
  error_status: string | null;
  missing_requirements: string[];
  rate_limit_remaining: number | null;
}

export interface GlobalMarketsOverview {
  us_markets: NormalizedQuote[];
  asian_markets: NormalizedQuote[];
  european_markets: NormalizedQuote[];
  sentiment: GlobalSentiment;
  sentiment_basis: string;
  positive_count: number;
  negative_count: number;
  neutral_count: number;
  unavailable_count: number;
  timestamp: string;
}

export interface MarketMovers {
  top_gainers: NormalizedQuote[];
  top_losers: NormalizedQuote[];
  most_active: NormalizedQuote[];
  note: string | null;
}

export interface IndiaVixAnalysis {
  quote: NormalizedQuote;
  volatility_trend: "RISING_VOLATILITY" | "FALLING_VOLATILITY" | "STABLE_VOLATILITY" | "UNAVAILABLE";
  interpretation_note: string;
}

export interface GiftNiftyAnalysis {
  quote: NormalizedQuote;
  nifty_previous_close: number | null;
  implied_gap_points: number | null;
  implied_gap_percent: number | null;
  opening_indication: "POSSIBLE_GAP_UP" | "POSSIBLE_GAP_DOWN" | "FLAT_OPENING" | "UNAVAILABLE";
  disclaimer: string;
}

export interface NseOverview {
  indices: NormalizedQuote[];
  india_vix: IndiaVixAnalysis;
  breadth: MarketBreadthData;
  movers: MarketMovers;
  timestamp: string;
}

export interface BseOverview {
  indices: NormalizedQuote[];
  breadth: MarketBreadthData;
  movers: MarketMovers;
  timestamp: string;
}

export interface DashboardSnapshot {
  global_markets: GlobalMarketsOverview;
  nse: NseOverview;
  bse: BseOverview;
  gift_nifty: GiftNiftyAnalysis;
  sources: DataSourceHealth[];
  timestamp: string;
}

export interface HealthResponse {
  status: string;
  app: string;
  version: string;
  environment: string;
  live_order_execution_enabled: boolean;
  allow_demo_data: boolean;
  enable_public_market_feed?: boolean;
  demo_mode_active?: boolean;
}

export type MarketBiasLabel =
  | "STRONG BULLISH"
  | "BULLISH"
  | "NEUTRAL"
  | "BEARISH"
  | "STRONG BEARISH"
  | "INSUFFICIENT DATA";

export type DirectionFactorId =
  | "global_markets"
  | "asian_markets"
  | "india_vix"
  | "gift_nifty"
  | "nifty_50"
  | "sensex"
  | "market_breadth"
  | "intraday_price_action"
  | "smc_structure";

export interface DirectionFactorConfig {
  factor_id: DirectionFactorId;
  order: number;
  label: string;
  enabled: boolean;
  weight: number;
  description: string;
}

export interface DirectionEngineConfig {
  factors: DirectionFactorConfig[];
  min_active_weight_pct: number;
}

export interface FactorEvaluation {
  factor_id: DirectionFactorId;
  order: number;
  label: string;
  enabled: boolean;
  raw_weight: number;
  normalized_weight_pct: number;
  effective_weight_pct: number;
  directional_signal: number | null;
  factor_score: number | null;
  weighted_contribution: number;
  stance: "BULLISH" | "BEARISH" | "NEUTRAL" | "DISABLED" | "UNAVAILABLE";
  data_status: DataStatus;
  reason: string;
}

export interface MarketDirectionReport {
  score: number | null;
  bias: MarketBiasLabel;
  is_probability: boolean;
  disclaimer: string;
  active_weight_coverage_pct: number;
  enabled_factor_count: number;
  available_factor_count: number;
  factors: FactorEvaluation[];
  conflicting_signals: string[];
  missing_data_warnings: string[];
  delayed_data_warnings: string[];
  calculation_explanation: string;
  timestamp: string;
}

export interface PreMarketBriefing {
  expected_opening: "POSSIBLE_GAP_UP" | "POSSIBLE_GAP_DOWN" | "FLAT_OPENING" | "UNAVAILABLE";
  expected_bias: MarketBiasLabel;
  gift_nifty_gap_points: number | null;
  gift_nifty_gap_percent: number | null;
  nifty_previous_close: number | null;
  sensex_previous_close: number | null;
  india_vix_value: number | null;
  global_summary: Record<string, number | null>;
  separation_note: string;
  missing_warnings: string[];
  timestamp: string;
}

export type Timeframe = "1m" | "3m" | "5m" | "15m" | "30m" | "1h" | "1d";

export interface InstrumentMetadata {
  symbol: string;
  display_name: string;
  exchange: string;
  region: MarketRegion;
  asset_class: "INDEX" | "EQUITY" | "VOLATILITY" | "FUTURES";
  verification_url: string | null;
}

export interface NormalizedCandle {
  timestamp: number;
  open: number;
  high: number;
  low: number;
  close: number;
  volume: number;
  is_closed: boolean;
}

export interface IndicatorPoint {
  timestamp: number;
  value: number | null;
}

export interface DivergenceEvent {
  kind: "BULLISH_DIVERGENCE" | "BEARISH_DIVERGENCE";
  timestamp: number;
  price: number;
  rsi: number;
  prior_timestamp: number;
  prior_price: number;
  prior_rsi: number;
}

export interface TechnicalIndicatorsOutput {
  ema_fast: IndicatorPoint[];
  ema_mid: IndicatorPoint[];
  ema_trend: IndicatorPoint[];
  rsi: IndicatorPoint[];
  ema_summary: {
    ema_fast_period: number;
    ema_mid_period: number;
    ema_trend_period: number;
    ema_fast_current: number | null;
    ema_mid_current: number | null;
    ema_trend_current: number | null;
    short_term_momentum: "BULLISH" | "BEARISH" | "NEUTRAL" | "UNAVAILABLE";
    long_term_trend: "BULLISH" | "BEARISH" | "NEUTRAL" | "UNAVAILABLE";
    ema_trend_label: "BULLISH" | "BEARISH" | "MIXED" | "UNAVAILABLE";
    note: string;
  };
  rsi_summary: {
    period: number;
    overbought_level: number;
    oversold_level: number;
    current: number | null;
    momentum: "BULLISH" | "BEARISH" | "NEUTRAL" | "UNAVAILABLE";
    zone: "OVERBOUGHT" | "OVERSOLD" | "NEUTRAL" | "UNAVAILABLE";
    divergences: DivergenceEvent[];
  };
  volume_summary: {
    current_volume: number | null;
    average_volume: number | null;
    relative_volume: number | null;
    is_volume_spike: boolean;
    strength: "STRONG" | "AVERAGE" | "WEAK" | "UNAVAILABLE";
    breakout_status:
      | "BREAKOUT_CONFIRMED"
      | "BREAKDOWN_CONFIRMED"
      | "LOW_VOLUME_BREAKOUT_WARNING"
      | "NONE"
      | "UNAVAILABLE";
    volume_is_proxy: boolean;
    note: string;
  };
}

export interface PriceLevel {
  price: number;
  zone_low: number;
  zone_high: number;
  kind: "SUPPORT" | "RESISTANCE" | "PDH" | "PDL" | "PDC" | "PIVOT";
  strength: "MAJOR" | "MINOR";
  touch_count: number;
  label: string;
}

export interface SupportResistanceOutput {
  levels: PriceLevel[];
  pdh: number | null;
  pdl: number | null;
  pdc: number | null;
  pivots: { pivot: number; r1: number; r2: number; s1: number; s2: number } | null;
  nearest_support: number | null;
  nearest_resistance: number | null;
}

export interface ChartIndicatorParams {
  ema_fast_period: number;
  ema_mid_period: number;
  ema_trend_period: number;
  rsi_period: number;
  rsi_overbought: number;
  rsi_oversold: number;
  swing_left?: number;
  swing_right?: number;
}

export interface SwingPoint {
  kind: "HIGH" | "LOW";
  structure_tag: "HH" | "HL" | "LH" | "LL" | "SH" | "SL";
  price: number;
  timestamp: number;
  confirmed_at_timestamp: number;
  bar_index: number;
}

export interface StructureBreakEvent {
  event_type: "BOS" | "CHoCH";
  direction: "BULLISH" | "BEARISH";
  status: "CONFIRMED" | "POTENTIAL";
  timestamp: number;
  broken_level: number;
  swing_timestamp: number;
  close_price: number;
}

export interface OrderBlock {
  direction: "BULLISH" | "BEARISH";
  high: number;
  low: number;
  creation_time: number;
  status: "FRESH" | "MITIGATED";
  mitigated_time: number | null;
}

export interface FairValueGap {
  direction: "BULLISH" | "BEARISH";
  top: number;
  bottom: number;
  creation_time: number;
  status: "FRESH" | "PARTIALLY_FILLED" | "FILLED";
  fill_percent: number;
}

export interface PremiumDiscountRange {
  range_high: number;
  range_low: number;
  equilibrium: number;
  current_zone: "PREMIUM" | "DISCOUNT" | "EQUILIBRIUM";
  position_percent: number;
}

export interface SmcAnalysisOutput {
  market_structure: "BULLISH" | "BEARISH" | "NEUTRAL";
  swings: SwingPoint[];
  bos_events: StructureBreakEvent[];
  choch_events: StructureBreakEvent[];
  order_blocks: OrderBlock[];
  fvgs: FairValueGap[];
  premium_discount: PremiumDiscountRange | null;
  nearest_bullish_ob: OrderBlock | null;
  nearest_bearish_ob: OrderBlock | null;
  nearest_bullish_fvg: FairValueGap | null;
  nearest_bearish_fvg: FairValueGap | null;
}

export interface CombinedAnalysisSummary {
  market_structure: "BULLISH" | "BEARISH" | "NEUTRAL";
  ema_trend: "BULLISH" | "BEARISH" | "MIXED" | "UNAVAILABLE";
  rsi_momentum: "BULLISH" | "BEARISH" | "NEUTRAL" | "UNAVAILABLE";
  volume: "STRONG" | "AVERAGE" | "WEAK" | "UNAVAILABLE";
  bos_status: string;
  choch_status: string;
  order_block_summary: string;
  fvg_summary: string;
  liquidity_summary: string;
  nearest_support: number | null;
  nearest_resistance: number | null;
  premium_discount: "PREMIUM" | "DISCOUNT" | "EQUILIBRIUM" | "UNAVAILABLE";
  final_analysis: "STRONG BULLISH" | "BULLISH" | "NEUTRAL" | "BEARISH" | "STRONG BEARISH" | "UNAVAILABLE";
  explanation_points: string[];
}

export interface LiquidityLevel {
  side: "BSL" | "SSL";
  pool_type:
    | "SWING_HIGH"
    | "SWING_LOW"
    | "EQUAL_HIGHS"
    | "EQUAL_LOWS"
    | "PDH"
    | "PDL"
    | "INTRADAY_HIGH"
    | "INTRADAY_LOW";
  price: number;
  created_timestamp: number;
  status: "UNSWEPT" | "SWEPT";
  swept_timestamp: number | null;
  label: string;
}

export interface LiquiditySweepEvent {
  sweep_type: "BSL_SWEEP" | "SSL_SWEEP";
  label: "BSL SWEEP" | "SSL SWEEP";
  pool_type: string;
  liquidity_level: number;
  sweep_candle_timestamp: number;
  sweep_extreme: number;
  close_price: number;
  wick_penetration: number;
  wick_penetration_pct: number;
  rejection_ratio: number;
  volume_confirmed: boolean;
  structure_confirmed: boolean;
  confirmation_status: "CONFIRMED" | "POTENTIAL" | "FAILED";
  direction: "BEARISH" | "BULLISH";
}

export interface LiquidityAlert {
  alert_id: string;
  alert_type:
    | "BSL_SWEEP"
    | "SSL_SWEEP"
    | "EQUAL_HIGHS_TARGETED"
    | "EQUAL_LOWS_TARGETED"
    | "PDH_SWEPT"
    | "PDL_SWEPT";
  instrument: string;
  timeframe: string;
  price: number;
  direction: "BULLISH" | "BEARISH" | "NEUTRAL";
  confirmation_status: string;
  timestamp: number;
  message: string;
}

export interface LiquidityAnalysisOutput {
  levels: LiquidityLevel[];
  sweeps: LiquiditySweepEvent[];
  alerts: LiquidityAlert[];
  nearest_bsl: LiquidityLevel | null;
  nearest_ssl: LiquidityLevel | null;
  latest_confirmed_sweep: LiquiditySweepEvent | null;
  summary_label: string;
}

export interface ChartPreferences {
  show_ema_fast: boolean;
  show_ema_mid: boolean;
  show_ema_trend: boolean;
  show_rsi: boolean;
  show_volume: boolean;
  show_bos: boolean;
  show_choch: boolean;
  show_order_blocks: boolean;
  show_fvg: boolean;
  show_liquidity_sweep: boolean;
  show_bsl: boolean;
  show_ssl: boolean;
  show_equal_highs: boolean;
  show_equal_lows: boolean;
  show_premium_discount: boolean;
  show_support: boolean;
  show_resistance: boolean;
  show_pdh_pdl: boolean;
  ema_fast_color: string;
  ema_mid_color: string;
  ema_trend_color: string;
  params: ChartIndicatorParams;
}

export interface ChartAnalysisResponse {
  symbol: string;
  exchange: string;
  timeframe: Timeframe;
  provider: string;
  status: DataStatus;
  session_status: MarketSessionStatus;
  is_simulated: boolean;
  volume_is_proxy: boolean;
  volume_source_note: string | null;
  candles: NormalizedCandle[];
  indicators: TechnicalIndicatorsOutput | null;
  support_resistance: SupportResistanceOutput | null;
  smc: SmcAnalysisOutput | null;
  liquidity: LiquidityAnalysisOutput | null;
  combined_analysis: CombinedAnalysisSummary | null;
  validation_warnings: string[];
  missing_reason: string | null;
}

export type ScannerCategory =
  | "ALL"
  | "BULLISH"
  | "BEARISH"
  | "LIQUIDITY_SWEEP"
  | "HIGH_MOMENTUM"
  | "VOLUME_BREAKOUT"
  | "SMC_BREAKOUT"
  | "REVERSAL";

export interface ScannerFilterCriteria {
  exchange: "ALL" | "NSE" | "BSE";
  timeframe: Timeframe;
  category: ScannerCategory;
  ema_crossover: "BULLISH" | "BEARISH" | null;
  ema_200_position: "ABOVE" | "BELOW" | null;
  rsi_min: number | null;
  rsi_max: number | null;
  min_relative_volume: number | null;
  require_volume_breakout: boolean;
  require_vwap_breakout: "ABOVE" | "BELOW" | null;
  require_bos: boolean;
  require_choch: boolean;
  require_bsl_sweep: boolean;
  require_ssl_sweep: boolean;
  require_ob_reaction: boolean;
  require_fvg_reaction: boolean;
  require_support_breakdown: boolean;
  require_resistance_breakout: boolean;
  require_pdh_breakout: boolean;
  require_pdl_breakdown: boolean;
}

export interface ScannerHit {
  symbol: string;
  display_name: string;
  exchange: string;
  timeframe: Timeframe;
  status: DataStatus;
  last_price: number | null;
  vwap: number | null;
  rsi: number | null;
  relative_volume: number | null;
  ema_trend: string;
  market_structure: string;
  combined_bias: string;
  matched_signals: string[];
  categories: ScannerCategory[];
}

export interface ScannerResponse {
  timeframe: Timeframe;
  total_scanned: number;
  available_count: number;
  matched_count: number;
  results: ScannerHit[];
  unavailable_symbols: string[];
}

export interface SetupRuleConfig {
  min_confirmations: number;
  min_risk_reward: number;
  require_market_bias_alignment: boolean;
  require_structure: boolean;
  require_liquidity_or_zone: boolean;
  require_ema_confirmation: boolean;
  require_rsi_momentum: boolean;
  require_volume_confirmation: boolean;
}

export interface TradeSetup {
  instrument: string;
  exchange: string;
  timeframe: Timeframe;
  direction: "BUY" | "SELL" | "NO_TRADE";
  data_status: DataStatus;
  entry_zone_low: number | null;
  entry_zone_high: number | null;
  stop_loss: number | null;
  target_1: number | null;
  target_2: number | null;
  target_3: number | null;
  risk_reward: number | null;
  invalidation_level: number | null;
  confirmation_factors: string[];
  missing_confirmations: string[];
  no_trade_reason: string | null;
  timestamp: string;
}

export interface Watchlist {
  id: number;
  name: string;
  symbols: string[];
}

export type AlertConditionType =
  | "PRICE_ABOVE"
  | "PRICE_BELOW"
  | "EMA_CROSS_BULLISH"
  | "EMA_CROSS_BEARISH"
  | "RSI_OVERBOUGHT"
  | "RSI_OVERSOLD"
  | "VOLUME_SPIKE"
  | "BOS"
  | "CHOCH"
  | "BSL_SWEEP"
  | "SSL_SWEEP"
  | "FVG_REACTION"
  | "OB_REACTION"
  | "SR_BREAKOUT";

export interface AlertRule {
  id: number;
  watchlist_id: number;
  symbol: string;
  timeframe: Timeframe;
  condition_type: AlertConditionType;
  threshold_value: number | null;
  enabled: boolean;
  last_triggered_event_key: string;
}

export interface TriggeredAlert {
  rule_id: number;
  symbol: string;
  timeframe: string;
  condition_type: string;
  event_key: string;
  message: string;
  timestamp: string;
}

export interface ChargeSchedule {
  brokerage_pct: number;
  max_brokerage_per_order: number;
  stt_sell_pct: number;
  nse_txn_pct: number;
  bse_txn_pct: number;
  sebi_fee_pct: number;
  stamp_duty_buy_pct: number;
  ipft_nse_pct: number;
  gst_pct: number;
}

export interface RiskLimitsConfig {
  default_capital: number;
  max_risk_per_trade_pct: number;
  max_daily_loss_pct: number;
  max_open_positions: number;
  default_slippage_bps: number;
}

export interface ChargeBreakdown {
  brokerage: number;
  stt: number;
  exchange_txn: number;
  sebi_fee: number;
  stamp_duty: number;
  ipft: number;
  gst: number;
  total_charges: number;
}

export interface RiskCalculationResult {
  side: "BUY" | "SELL";
  exchange: "NSE" | "BSE";
  capital: number;
  risk_percent: number;
  max_risk_amount: number;
  recommended_quantity: number;
  effective_quantity: number;
  position_value: number;
  risk_per_unit: number;
  reward_per_unit: number;
  gross_potential_loss: number;
  gross_potential_profit: number;
  charges_at_target: ChargeBreakdown;
  charges_at_stop: ChargeBreakdown;
  net_potential_loss: number;
  net_potential_profit: number;
  risk_reward_gross: number;
  risk_reward_net: number;
  breakeven_points: number;
  warnings: string[];
}

export interface PaperTrade {
  id: number;
  symbol: string;
  exchange: string;
  side: "BUY" | "SELL";
  quantity: number;
  requested_entry_price: number;
  entry_price: number;
  exit_price: number | null;
  stop_loss: number;
  target: number;
  slippage_bps: number;
  status: "OPEN" | "CLOSED";
  gross_pnl: number;
  charges: number;
  net_pnl: number;
  strategy: string;
  trade_reason: string;
  screenshot_ref: string;
  notes: string;
  opened_at: string;
  closed_at: string | null;
}

export interface PaperPerformanceStats {
  total_trades: number;
  open_trades: number;
  winning_trades: number;
  losing_trades: number;
  win_rate: number;
  gross_pnl: number;
  total_charges: number;
  net_pnl: number;
  average_win: number;
  average_loss: number;
  profit_factor: number | null;
  max_drawdown: number;
  strategy_performance: {
    strategy: string;
    trades: number;
    win_rate: number;
    net_pnl: number;
  }[];
  live_order_execution_enabled: boolean;
}

export type BacktestStrategyId =
  | "EMA_CROSSOVER"
  | "RSI_REVERSAL"
  | "VOLUME_BREAKOUT"
  | "BOS_FOLLOW"
  | "CHOCH_REVERSAL"
  | "LIQUIDITY_SWEEP"
  | "OB_REACTION"
  | "FVG_REACTION"
  | "SR_BREAKOUT";

export interface SegmentMetrics {
  total_trades: number;
  winning_trades: number;
  losing_trades: number;
  win_rate: number;
  profit_factor: number | null;
  gross_profit: number;
  total_charges: number;
  net_profit: number;
  max_drawdown: number;
  max_drawdown_pct: number;
}

export interface BacktestTrade {
  side: "BUY" | "SELL";
  entry_timestamp: number;
  entry_price: number;
  exit_timestamp: number;
  exit_price: number;
  quantity: number;
  stop_loss: number;
  target: number;
  exit_reason: "TARGET" | "STOP_LOSS" | "END_OF_SERIES";
  gross_pnl: number;
  charges: number;
  net_pnl: number;
  sample_segment: "IN_SAMPLE" | "OUT_OF_SAMPLE";
}

export interface EquityPoint {
  timestamp: number;
  equity: number;
  drawdown: number;
}

export interface BacktestResponse {
  symbol: string;
  exchange: string;
  timeframe: Timeframe;
  strategy: BacktestStrategyId;
  use_ema_200_filter: boolean;
  candle_count: number;
  overall: SegmentMetrics;
  in_sample: SegmentMetrics | null;
  out_of_sample: SegmentMetrics | null;
  equity_curve: EquityPoint[];
  trades: BacktestTrade[];
  execution_assumptions: string[];
  disclaimer: string;
}
