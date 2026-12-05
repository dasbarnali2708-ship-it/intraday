import React from "react";
import { AlertTriangle, Compass, ExternalLink, Layers, Sparkles } from "lucide-react";
import { QuoteCard, formatNum, formatTimestamp } from "../components/QuoteCard";
import { DataStatusBadge, SentimentBadge } from "../components/StatusBadges";
import { TradingViewWidget } from "../components/TradingViewWidget";
import type {
  DashboardSnapshot,
  MarketBreadthData,
  MarketDirectionReport,
  NavTabId,
  NormalizedQuote,
} from "../types/market";
import { BiasBadge } from "./MarketAnalysisView";

interface DashboardViewProps {
  snapshot: DashboardSnapshot | null;
  directionReport: MarketDirectionReport | null;
  loading: boolean;
  error: string | null;
  demoModeActive: boolean;
  publicFeedActive: boolean;
  onToggleDemoMode: (enabled: boolean) => Promise<void>;
  onSelectQuote: (quote: NormalizedQuote) => void;
  onNavigate: (tab: NavTabId) => void;
}

const BreadthCard: React.FC<{ title: string; breadth: MarketBreadthData }> = ({ title, breadth }) => (
  <div className="rounded-lg border border-terminal-border bg-terminal-card p-3.5">
    <div className="flex items-center justify-between gap-2">
      <h4 className="text-xs font-semibold text-slate-200">{title}</h4>
      <div className="flex items-center gap-2">
        {breadth.exchange === "NSE" && (
          <a
            href="https://www.nseindia.com/market-data/pre-open-market-cm-and-emerge-market"
            target="_blank"
            rel="noopener noreferrer"
            className="inline-flex items-center gap-1 rounded border border-slate-700 bg-slate-900 px-1.5 py-0.5 text-[10px] font-medium text-sky-400 hover:border-sky-500/40 hover:text-sky-300"
          >
            Pre-Open (Before 9:15) <ExternalLink className="h-2.5 w-2.5" />
          </a>
        )}
        <DataStatusBadge status={breadth.status} />
      </div>
    </div>
    <div className="mt-3 grid grid-cols-4 gap-2 text-center">
      <div className="rounded bg-slate-900/70 p-2">
        <div className="text-[10px] text-slate-500">Advances</div>
        <div className="font-mono text-sm font-bold text-emerald-400">
          {breadth.advances !== null ? breadth.advances : "—"}
        </div>
      </div>
      <div className="rounded bg-slate-900/70 p-2">
        <div className="text-[10px] text-slate-500">Declines</div>
        <div className="font-mono text-sm font-bold text-rose-400">
          {breadth.declines !== null ? breadth.declines : "—"}
        </div>
      </div>
      <div className="rounded bg-slate-900/70 p-2">
        <div className="text-[10px] text-slate-500">A/D Ratio</div>
        <div className="font-mono text-sm font-bold text-slate-100">
          {breadth.ad_ratio !== null ? breadth.ad_ratio.toFixed(2) : "—"}
        </div>
      </div>
      <div className="rounded bg-slate-900/70 p-2">
        <div className="text-[10px] text-slate-500">Turnover</div>
        <div className="font-mono text-sm font-bold text-slate-100">
          {breadth.turnover !== null ? formatNum(breadth.turnover, 0) : "—"}
        </div>
      </div>
    </div>
    {breadth.advances === null &&
      breadth.tracked_count !== null &&
      breadth.tracked_count !== undefined &&
      breadth.tracked_count > 0 && (
        <div className="mt-2 rounded bg-slate-900/80 px-2.5 py-1.5 text-[11px] text-slate-300">
          Tracked {breadth.exchange} Equities ({breadth.tracked_count}):{" "}
          <span className="font-semibold text-emerald-400">{breadth.tracked_advances ?? 0} Adv</span>
          {" · "}
          <span className="font-semibold text-rose-400">{breadth.tracked_declines ?? 0} Dec</span>
          <span className="text-slate-500"> (sample only · full exchange requires vendor feed)</span>
        </div>
      )}
    {breadth.missing_reason && (
      <p className="mt-2 text-[11px] text-slate-400">{breadth.missing_reason}</p>
    )}
  </div>
);

const MoversListCard: React.FC<{
  title: string;
  items: NormalizedQuote[];
  emptyText: string;
  onSelectQuote: (q: NormalizedQuote) => void;
}> = ({ title, items, emptyText, onSelectQuote }) => (
  <div className="rounded-lg border border-terminal-border bg-terminal-card p-3.5">
    <h4 className="text-xs font-semibold uppercase tracking-wider text-slate-300">{title}</h4>
    {items.length === 0 ? (
      <p className="mt-3 text-xs text-slate-500">{emptyText}</p>
    ) : (
      <div className="mt-2.5 divide-y divide-slate-800/70">
        {items.map((item) => (
          <button
            key={`${item.exchange}-${item.symbol}`}
            onClick={() => onSelectQuote(item)}
            className="flex w-full items-center justify-between py-2 text-left text-xs hover:bg-slate-800/40 px-1 rounded"
          >
            <div>
              <div className="font-semibold text-slate-200">{item.symbol}</div>
              <div className="text-[10px] text-slate-500">{item.exchange}</div>
            </div>
            <div className="text-right font-mono tabular-nums">
              <div className="text-slate-200">{formatNum(item.last_price)}</div>
              <div
                className={
                  (item.change_percent ?? 0) >= 0 ? "text-emerald-400 text-[11px]" : "text-rose-400 text-[11px]"
                }
              >
                {item.change_percent !== null
                  ? `${item.change_percent >= 0 ? "+" : ""}${item.change_percent.toFixed(2)}%`
                  : "—"}
              </div>
            </div>
          </button>
        ))}
      </div>
    )}
  </div>
);

export const DashboardView: React.FC<DashboardViewProps> = ({
  snapshot,
  directionReport,
  loading,
  error,
  demoModeActive,
  publicFeedActive,
  onToggleDemoMode,
  onSelectQuote,
  onNavigate,
}) => {
  if (loading && !snapshot) {
    return (
      <div className="flex h-64 flex-col items-center justify-center gap-2 text-center text-sm text-slate-300">
        <div>Loading market intelligence snapshot...</div>
        <div className="text-xs text-slate-500">
          Connecting to backend feed (first wake after idle on free hosting may take 20–40s).
        </div>
      </div>
    );
  }

  if (error && !snapshot) {
    return (
      <div className="rounded-lg border border-rose-500/30 bg-rose-500/10 p-4 text-sm text-rose-300">
        Failed to load dashboard snapshot: {error}
      </div>
    );
  }

  if (!snapshot) return null;

  const { global_markets, nse, bse, gift_nifty, sources } = snapshot;
  const unconfiguredCount = sources.filter((s) => !s.configured).length;
  const nifty50 = nse.indices.find((q) => q.symbol === "NIFTY 50");
  const bankNifty = nse.indices.find((q) => q.symbol === "BANK NIFTY");
  const sensex = bse.indices.find((q) => q.symbol === "SENSEX");

  return (
    <div className="space-y-5">
      {/* Data Source Honesty Banner */}
      {demoModeActive ? (
        <div className="flex flex-col justify-between gap-3 rounded-lg border border-purple-500/35 bg-purple-500/10 p-3.5 sm:flex-row sm:items-center">
          <div className="flex items-start gap-2.5">
            <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-purple-300" />
            <div className="text-xs text-purple-100">
              <span className="font-semibold">DEMO DATA (SIMULATED) ACTIVE:</span> Displaying simulated sample
              market values for offline testing. Not live exchange quotes — configure authorized API keys in{" "}
              <code className="rounded bg-black/30 px-1">.env</code> for live feeds.
            </div>
          </div>
          <button
            onClick={() => void onToggleDemoMode(false)}
            className="shrink-0 rounded border border-purple-400/40 bg-purple-500/20 px-3 py-1.5 text-xs font-semibold text-purple-200 hover:bg-purple-500/30"
          >
            Exit Demo Mode
          </button>
        </div>
      ) : (
        !publicFeedActive &&
        unconfiguredCount > 0 && (
          <div className="flex flex-col justify-between gap-3 rounded-lg border border-amber-500/30 bg-amber-500/10 p-3.5 sm:flex-row sm:items-center">
            <div className="flex items-start gap-2.5">
              <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-400" />
              <div className="text-xs text-amber-200">
                <span className="font-semibold">
                  {unconfiguredCount} of {sources.length} market data adapters are unconfigured.
                </span>{" "}
                No fake live prices are displayed. Add authorized API keys in{" "}
                <code className="rounded bg-black/30 px-1">.env</code>, or preview the platform with clearly labeled
                simulated DEMO DATA.
              </div>
            </div>
            <div className="flex shrink-0 flex-wrap gap-2">
              <button
                onClick={() => void onToggleDemoMode(true)}
                className="rounded border border-purple-400/40 bg-purple-500/20 px-3 py-1.5 text-xs font-semibold text-purple-200 hover:bg-purple-500/30"
              >
                Enable DEMO DATA Preview
              </button>
              <button
                onClick={() => onNavigate("settings")}
                className="rounded border border-amber-400/40 bg-amber-500/20 px-3 py-1.5 text-xs font-semibold text-amber-200 hover:bg-amber-500/30"
              >
                Inspect Data Sources
              </button>
            </div>
          </div>
        )
      )}

      {/* 1. Global Market Overview Header */}
      <section className="rounded-lg border border-terminal-border bg-terminal-panel p-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-sm font-bold text-white">1. Global Market Overview</h2>
            <p className="mt-0.5 text-xs text-slate-400">{global_markets.sentiment_basis}</p>
          </div>
          <div className="flex items-center gap-3">
            <SentimentBadge sentiment={global_markets.sentiment} />
            <button
              onClick={() => onNavigate("global-markets")}
              className="text-xs font-medium text-sky-400 hover:text-sky-300"
            >
              Full Global View →
            </button>
          </div>
        </div>
      </section>

      {/* 2-6. US Markets: Dow Jones, S&P 500, NASDAQ, Russell 2000, VIX */}
      <section>
        <div className="mb-2.5 flex items-center justify-between">
          <h2 className="text-xs font-bold uppercase tracking-wider text-slate-300">
            US Benchmarks & Volatility (Dow Jones · S&P 500 · NASDAQ · Russell 2000 · VIX)
          </h2>
          <a
            href="https://www.investing.com/indices/usa-indices"
            target="_blank"
            rel="noopener noreferrer"
            className="inline-flex items-center gap-1 text-[11px] text-sky-400 hover:text-sky-300"
          >
            Investing.com <ExternalLink className="h-3 w-3" />
          </a>
        </div>
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-5">
          {global_markets.us_markets.map((q) => (
            <QuoteCard key={q.symbol} quote={q} compact onSelect={onSelectQuote} />
          ))}
        </div>
      </section>

      {/* 7. Asian Markets + European Snapshot */}
      <section>
        <div className="mb-2.5 flex items-center justify-between">
          <h2 className="text-xs font-bold uppercase tracking-wider text-slate-300">
            Asian Markets (Nikkei 225 · Hang Seng · Shanghai · KOSPI · GIFT NIFTY)
          </h2>
          <button
            onClick={() => onNavigate("global-markets")}
            className="text-[11px] text-sky-400 hover:text-sky-300"
          >
            + European Markets ({global_markets.european_markets.length})
          </button>
        </div>
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-5">
          {global_markets.asian_markets.map((q) => (
            <QuoteCard key={q.symbol} quote={q} compact onSelect={onSelectQuote} />
          ))}
        </div>
      </section>

      {/* 8-12. Core Indian Indices: NIFTY 50, BANK NIFTY, SENSEX, GIFT NIFTY, India VIX */}
      <section>
        <div className="mb-2.5 flex items-center justify-between">
          <h2 className="text-xs font-bold uppercase tracking-wider text-slate-300">
            Indian Benchmarks · GIFT NIFTY · India VIX
          </h2>
          <div className="flex gap-3 text-[11px]">
            <button onClick={() => onNavigate("nse")} className="text-sky-400 hover:text-sky-300">
              NSE Desk →
            </button>
            <button onClick={() => onNavigate("bse")} className="text-sky-400 hover:text-sky-300">
              BSE Desk →
            </button>
          </div>
        </div>
        <div className="grid grid-cols-1 gap-3 md:grid-cols-2 xl:grid-cols-5">
          {nifty50 && <QuoteCard quote={nifty50} onSelect={onSelectQuote} />}
          {bankNifty && <QuoteCard quote={bankNifty} onSelect={onSelectQuote} />}
          {sensex && <QuoteCard quote={sensex} onSelect={onSelectQuote} />}

          {/* Dedicated GIFT NIFTY Summary Card */}
          <div className="rounded-lg border border-terminal-border bg-terminal-card p-3.5 hover:border-slate-600">
            <div className="flex items-center justify-between">
              <span className="text-xs font-bold text-white">GIFT NIFTY</span>
              {gift_nifty.quote.last_price !== null ? (
                <DataStatusBadge status={gift_nifty.quote.status} />
              ) : (
                <span className="rounded bg-sky-500/15 px-1.5 py-0.5 text-[10px] font-semibold text-sky-300">
                  TRADINGVIEW LIVE
                </span>
              )}
            </div>

            {gift_nifty.quote.last_price !== null ? (
              <>
                <div className="mt-2 font-mono text-lg font-bold tabular-nums text-white">
                  {formatNum(gift_nifty.quote.last_price)}
                </div>
                <div className="mt-1 text-xs font-semibold text-sky-300">
                  Opening Indication: {gift_nifty.opening_indication.replace(/_/g, " ")}
                </div>
                <div className="mt-2 text-[10px] text-slate-400">
                  vs NIFTY Close: {formatNum(gift_nifty.nifty_previous_close)} | Updated:{" "}
                  {formatTimestamp(gift_nifty.quote.timestamp)}
                </div>
              </>
            ) : (
              <div className="mt-2">
                <TradingViewWidget mode="single-quote" symbol="NSEIX:NIFTY1!" />
                <div className="mt-1 flex items-center justify-between gap-2 text-[10px] text-slate-400">
                  <span>Before 9:15 IST: Green (+) Positive · Red (−) Negative</span>
                  <span>NIFTY Close: {formatNum(gift_nifty.nifty_previous_close)}</span>
                </div>
              </div>
            )}

            <div className="mt-2 flex items-center justify-between gap-2">
              <button
                type="button"
                onClick={() => onNavigate("gift-nifty")}
                className="text-[11px] font-medium text-sky-400 hover:text-sky-300"
              >
                Open GIFT NIFTY Chart →
              </button>
              <a
                href="https://in.tradingview.com/symbols/NSEIX-NIFTY1!/"
                target="_blank"
                rel="noopener noreferrer"
                className="text-[10px] text-slate-400 hover:text-slate-200"
              >
                TradingView ↗
              </a>
            </div>
            <p className="mt-1.5 text-[10px] text-slate-500">{gift_nifty.disclaimer}</p>
          </div>

          {/* Dedicated India VIX Summary Card */}
          <div
            role="button"
            tabIndex={0}
            onClick={() => onSelectQuote(nse.india_vix.quote)}
            onKeyDown={(e) => {
              if (e.key === "Enter" || e.key === " ") {
                e.preventDefault();
                onSelectQuote(nse.india_vix.quote);
              }
            }}
            className="cursor-pointer rounded-lg border border-terminal-border bg-terminal-card p-3.5 hover:border-slate-600"
          >
            <div className="flex items-center justify-between">
              <span className="text-xs font-bold text-white">INDIA VIX</span>
              <DataStatusBadge status={nse.india_vix.quote.status} />
            </div>
            <div className="mt-2 font-mono text-lg font-bold tabular-nums text-white">
              {nse.india_vix.quote.last_price !== null ? formatNum(nse.india_vix.quote.last_price) : "—"}
            </div>
            <div className="mt-1 text-xs font-semibold text-amber-300">
              Regime: {nse.india_vix.volatility_trend.replace(/_/g, " ")}
            </div>
            <p className="mt-2 text-[10px] text-slate-400">{nse.india_vix.interpretation_note}</p>
          </div>
        </div>
      </section>

      {/* 13. Market Breadth */}
      <section className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <BreadthCard title="NSE Market Breadth" breadth={nse.breadth} />
        <BreadthCard title="BSE Market Breadth" breadth={bse.breadth} />
      </section>

      {/* 14-16. Top Gainers, Top Losers, Most Active */}
      <section className="grid grid-cols-1 gap-4 lg:grid-cols-3">
        <MoversListCard
          title="Top Gainers (NSE)"
          items={nse.movers.top_gainers}
          emptyText={nse.movers.note ?? "No gainer data available."}
          onSelectQuote={onSelectQuote}
        />
        <MoversListCard
          title="Top Losers (NSE)"
          items={nse.movers.top_losers}
          emptyText={nse.movers.note ?? "No loser data available."}
          onSelectQuote={onSelectQuote}
        />
        <MoversListCard
          title="Most Active Stocks (NSE)"
          items={nse.movers.most_active}
          emptyText={nse.movers.note ?? "No volume-ranked equity data available."}
          onSelectQuote={onSelectQuote}
        />
      </section>

      {/* 17-18. Market Direction Confirmation & Intraday Opportunities */}
      <section className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <div className="rounded-lg border border-terminal-border bg-terminal-panel p-4">
          <div className="flex items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <Compass className="h-4 w-4 text-emerald-400" />
              <h3 className="text-xs font-bold uppercase tracking-wider text-white">
                17. Market Direction Confirmation
              </h3>
            </div>
            {directionReport ? (
              <BiasBadge bias={directionReport.bias} />
            ) : (
              <span className="rounded bg-slate-800 px-2 py-0.5 text-[10px] font-semibold text-slate-300">
                EVALUATING
              </span>
            )}
          </div>
          <div className="mt-3 flex items-baseline justify-between">
            <div className="font-mono text-2xl font-bold tabular-nums text-white">
              {directionReport?.score !== null && directionReport?.score !== undefined
                ? `${directionReport.score.toFixed(1)} / 100`
                : "— / 100"}
            </div>
            <div className="text-[11px] text-slate-400">
              Coverage: {directionReport ? `${directionReport.active_weight_coverage_pct.toFixed(0)}%` : "—"} (
              {directionReport?.available_factor_count ?? 0}/{directionReport?.enabled_factor_count ?? 9} active)
            </div>
          </div>
          <p className="mt-2 text-xs text-slate-400">
            {directionReport?.calculation_explanation ??
              "Weighted confirmation across Global, Asian, VIX, GIFT NIFTY, NIFTY 50, SENSEX, Breadth & Price Action."}
          </p>
          <button
            onClick={() => onNavigate("market-analysis")}
            className="mt-3 inline-flex items-center gap-1 text-xs font-medium text-emerald-400 hover:text-emerald-300"
          >
            Configure Weights & View 9-Factor Breakdown →
          </button>
        </div>

        <div className="rounded-lg border border-terminal-border bg-terminal-panel p-4">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <Sparkles className="h-4 w-4 text-sky-400" />
              <h3 className="text-xs font-bold uppercase tracking-wider text-white">
                18. Intraday Opportunities & Trade Setups
              </h3>
            </div>
            <span className="rounded bg-slate-800 px-2 py-0.5 text-[10px] font-semibold text-amber-300">
              LIVE ENGINE · NO TRADE UNCONFIRMED
            </span>
          </div>
          <p className="mt-2 text-xs text-slate-400">
            Shared Scanner & Trade Setup Engine active. Requires aligned structure, EMA, RSI/Volume, and R:R
            confirmations before generating BUY/SELL entries — defaults to NO TRADE otherwise.
          </p>
          <div className="mt-3 flex gap-4">
            <button
              onClick={() => onNavigate("stock-scanner")}
              className="inline-flex items-center gap-1 text-xs font-medium text-emerald-400 hover:text-emerald-300"
            >
              <Layers className="h-3.5 w-3.5" /> Open Stock Scanner →
            </button>
            <button
              onClick={() => onNavigate("trading-signals")}
              className="inline-flex items-center gap-1 text-xs font-medium text-sky-400 hover:text-sky-300"
            >
              Open Trade Setup Engine →
            </button>
          </div>
        </div>
      </section>
    </div>
  );
};
