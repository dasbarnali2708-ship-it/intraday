import React from "react";
import { ExternalLink } from "lucide-react";
import { QuoteCard, formatNum } from "../components/QuoteCard";
import { DataStatusBadge } from "../components/StatusBadges";
import type { BseOverview, NormalizedQuote } from "../types/market";

interface BseViewProps {
  data: BseOverview | null;
  onSelectQuote: (quote: NormalizedQuote) => void;
}

export const BseView: React.FC<BseViewProps> = ({ data, onSelectQuote }) => {
  if (!data) return <div className="text-sm text-slate-400">Loading BSE India overview...</div>;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-terminal-border bg-terminal-panel p-4">
        <div>
          <h2 className="text-sm font-bold text-white">BSE India (SENSEX & BANKEX)</h2>
          <p className="mt-0.5 text-xs text-slate-400">
            SENSEX, BANKEX, BSE Market Breadth, Turnover, Trading Volume & Movers
          </p>
        </div>
        <a
          href="https://www.bseindia.com/"
          target="_blank"
          rel="noopener noreferrer"
          className="inline-flex items-center gap-1 rounded border border-terminal-border bg-terminal-card px-2.5 py-1.5 text-xs text-sky-400 hover:bg-slate-800"
        >
          BSE India Official <ExternalLink className="h-3.5 w-3.5" />
        </a>
      </div>

      <section className="grid grid-cols-1 gap-4 md:grid-cols-2">
        {data.indices.map((q) => (
          <QuoteCard key={q.symbol} quote={q} onSelect={onSelectQuote} />
        ))}
      </section>

      <section className="rounded-lg border border-terminal-border bg-terminal-card p-4">
        <div className="flex items-center justify-between">
          <h3 className="text-xs font-bold uppercase tracking-wider text-slate-200">
            BSE Market Breadth, Turnover & Volume
          </h3>
          <DataStatusBadge status={data.breadth.status} />
        </div>
        <div className="mt-3 grid grid-cols-2 gap-3 sm:grid-cols-5">
          {[
            ["Advances", data.breadth.advances ?? "—"],
            ["Declines", data.breadth.declines ?? "—"],
            ["A/D Ratio", data.breadth.ad_ratio !== null ? data.breadth.ad_ratio.toFixed(2) : "—"],
            ["Market Turnover", formatNum(data.breadth.turnover)],
            ["Trading Volume", formatNum(data.breadth.total_volume, 0)],
          ].map(([label, val]) => (
            <div key={String(label)} className="rounded bg-slate-900/70 p-2.5">
              <div className="text-[10px] text-slate-500">{label}</div>
              <div className="mt-0.5 font-mono text-sm font-bold text-white">{val}</div>
            </div>
          ))}
        </div>
        {data.breadth.missing_reason && (
          <p className="mt-2 text-xs text-slate-400">{data.breadth.missing_reason}</p>
        )}
      </section>
    </div>
  );
};
