import React from "react";
import { ExternalLink } from "lucide-react";
import { QuoteCard } from "../components/QuoteCard";
import { SentimentBadge } from "../components/StatusBadges";
import type { GlobalMarketsOverview, NormalizedQuote } from "../types/market";

interface GlobalMarketsViewProps {
  data: GlobalMarketsOverview | null;
  onSelectQuote: (quote: NormalizedQuote) => void;
}

export const GlobalMarketsView: React.FC<GlobalMarketsViewProps> = ({ data, onSelectQuote }) => {
  if (!data) {
    return <div className="text-sm text-slate-400">Loading global markets...</div>;
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-terminal-border bg-terminal-panel p-4">
        <div>
          <h2 className="text-sm font-bold text-white">Global Market Intelligence (Investing.com Reference)</h2>
          <p className="mt-1 text-xs text-slate-400">{data.sentiment_basis}</p>
        </div>
        <div className="flex items-center gap-3">
          <SentimentBadge sentiment={data.sentiment} />
          <a
            href="https://www.investing.com/indices/major-indices"
            target="_blank"
            rel="noopener noreferrer"
            className="inline-flex items-center gap-1 rounded border border-terminal-border bg-terminal-card px-2.5 py-1.5 text-xs text-sky-400 hover:bg-slate-800"
          >
            Verify on Investing.com <ExternalLink className="h-3.5 w-3.5" />
          </a>
        </div>
      </div>

      <section>
        <h3 className="mb-3 text-xs font-bold uppercase tracking-wider text-slate-300">
          US Markets (Dow Jones · S&P 500 · NASDAQ · Russell 2000 · VIX)
        </h3>
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-5">
          {data.us_markets.map((q) => (
            <QuoteCard key={q.symbol} quote={q} onSelect={onSelectQuote} />
          ))}
        </div>
      </section>

      <section>
        <h3 className="mb-3 text-xs font-bold uppercase tracking-wider text-slate-300">
          Asian Markets (Nikkei 225 · Hang Seng · Shanghai Composite · KOSPI · GIFT NIFTY)
        </h3>
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-5">
          {data.asian_markets.map((q) => (
            <QuoteCard key={q.symbol} quote={q} onSelect={onSelectQuote} />
          ))}
        </div>
      </section>

      <section>
        <h3 className="mb-3 text-xs font-bold uppercase tracking-wider text-slate-300">
          European Markets (DAX · FTSE 100 · CAC 40)
        </h3>
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">
          {data.european_markets.map((q) => (
            <QuoteCard key={q.symbol} quote={q} onSelect={onSelectQuote} />
          ))}
        </div>
      </section>
    </div>
  );
};
