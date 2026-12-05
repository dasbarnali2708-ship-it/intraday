import React from "react";
import { ExternalLink } from "lucide-react";
import { QuoteCard, formatNum } from "../components/QuoteCard";
import { DataStatusBadge } from "../components/StatusBadges";
import type { NormalizedQuote, NseOverview } from "../types/market";

interface NseViewProps {
  data: NseOverview | null;
  onSelectQuote: (quote: NormalizedQuote) => void;
}

export const NseView: React.FC<NseViewProps> = ({ data, onSelectQuote }) => {
  if (!data) return <div className="text-sm text-slate-400">Loading NSE India overview...</div>;

  const nifty50 = data.indices.find((q) => q.symbol === "NIFTY 50");

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-terminal-border bg-terminal-panel p-4">
        <div>
          <h2 className="text-sm font-bold text-white">NSE India Cash & Index Market</h2>
          <p className="mt-0.5 text-xs text-slate-400">
            NIFTY 50, BANK NIFTY, FINNIFTY, MIDCAP SELECT, NIFTY NEXT 50, India VIX & Market Breadth
          </p>
        </div>
        <a
          href="https://www.nseindia.com/"
          target="_blank"
          rel="noopener noreferrer"
          className="inline-flex items-center gap-1 rounded border border-terminal-border bg-terminal-card px-2.5 py-1.5 text-xs text-sky-400 hover:bg-slate-800"
        >
          NSE India Official <ExternalLink className="h-3.5 w-3.5" />
        </a>
      </div>

      <section className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-5">
        {data.indices.map((q) => (
          <QuoteCard key={q.symbol} quote={q} onSelect={onSelectQuote} />
        ))}
      </section>

      {/* NIFTY 50 Valuation & 52-Week Range (Section 3.2) */}
      {nifty50 && (
        <section className="rounded-lg border border-terminal-border bg-terminal-card p-4">
          <div className="flex items-center justify-between">
            <h3 className="text-xs font-bold uppercase tracking-wider text-slate-200">
              NIFTY 50 Fundamentals & 52-Week Range
            </h3>
            <DataStatusBadge status={nifty50.status} />
          </div>
          <div className="mt-3 grid grid-cols-2 gap-3 sm:grid-cols-5">
            {[
              ["52W High", formatNum(nifty50.week_52_high)],
              ["52W Low", formatNum(nifty50.week_52_low)],
              ["P/E", formatNum(nifty50.pe)],
              ["P/B", formatNum(nifty50.pb)],
              ["Dividend Yield", nifty50.dividend_yield !== null ? `${nifty50.dividend_yield.toFixed(2)}%` : "—"],
            ].map(([label, val]) => (
              <div key={label} className="rounded bg-slate-900/70 p-2.5">
                <div className="text-[10px] text-slate-500">{label}</div>
                <div className="mt-0.5 font-mono text-sm font-bold tabular-nums text-white">{val}</div>
              </div>
            ))}
          </div>
        </section>
      )}

      {/* India VIX + NSE Breadth */}
      <section className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <div className="rounded-lg border border-terminal-border bg-terminal-card p-4">
          <div className="flex items-center justify-between">
            <h3 className="text-xs font-bold uppercase tracking-wider text-slate-200">India VIX Volatility Monitor</h3>
            <DataStatusBadge status={data.india_vix.quote.status} />
          </div>
          <div className="mt-3 flex items-baseline gap-4">
            <span className="font-mono text-2xl font-bold text-white">
              {formatNum(data.india_vix.quote.last_price)}
            </span>
            <span className="rounded border border-amber-500/30 bg-amber-500/10 px-2 py-0.5 text-xs font-semibold text-amber-300">
              {data.india_vix.volatility_trend.replace(/_/g, " ")}
            </span>
          </div>
          <p className="mt-2 text-xs text-slate-400">{data.india_vix.interpretation_note}</p>
        </div>

        <div className="rounded-lg border border-terminal-border bg-terminal-card p-4">
          <div className="flex items-center justify-between">
            <h3 className="text-xs font-bold uppercase tracking-wider text-slate-200">NSE Advances & Declines</h3>
            <DataStatusBadge status={data.breadth.status} />
          </div>
          <div className="mt-3 grid grid-cols-4 gap-2 text-center">
            <div className="rounded bg-slate-900/70 p-2">
              <div className="text-[10px] text-slate-500">Advances</div>
              <div className="font-mono text-sm font-bold text-emerald-400">{data.breadth.advances ?? "—"}</div>
            </div>
            <div className="rounded bg-slate-900/70 p-2">
              <div className="text-[10px] text-slate-500">Declines</div>
              <div className="font-mono text-sm font-bold text-rose-400">{data.breadth.declines ?? "—"}</div>
            </div>
            <div className="rounded bg-slate-900/70 p-2">
              <div className="text-[10px] text-slate-500">Unchanged</div>
              <div className="font-mono text-sm font-bold text-slate-300">{data.breadth.unchanged ?? "—"}</div>
            </div>
            <div className="rounded bg-slate-900/70 p-2">
              <div className="text-[10px] text-slate-500">A/D Ratio</div>
              <div className="font-mono text-sm font-bold text-white">
                {data.breadth.ad_ratio !== null ? data.breadth.ad_ratio.toFixed(2) : "—"}
              </div>
            </div>
          </div>
          {data.breadth.missing_reason && (
            <p className="mt-2 text-xs text-slate-400">{data.breadth.missing_reason}</p>
          )}
        </div>
      </section>
    </div>
  );
};
