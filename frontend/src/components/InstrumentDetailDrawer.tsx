import React from "react";
import { ExternalLink, LineChart, X } from "lucide-react";
import type { NavTabId, NormalizedQuote } from "../types/market";
import { formatNum, formatTimestamp } from "./QuoteCard";
import { DataStatusBadge, SessionBadge } from "./StatusBadges";

interface InstrumentDetailDrawerProps {
  quote: NormalizedQuote | null;
  onClose: () => void;
  onNavigate: (tab: NavTabId, symbol?: string) => void;
}

export const InstrumentDetailDrawer: React.FC<InstrumentDetailDrawerProps> = ({
  quote,
  onClose,
  onNavigate,
}) => {
  if (!quote) return null;

  const detailTabMap: Partial<Record<string, NavTabId>> = {
    "NIFTY 50": "nse",
    "BANK NIFTY": "nse",
    FINNIFTY: "nse",
    "NIFTY MIDCAP SELECT": "nse",
    "NIFTY NEXT 50": "nse",
    "INDIA VIX": "nse",
    SENSEX: "bse",
    BANKEX: "bse",
    "GIFT NIFTY": "gift-nifty",
    "DOW JONES": "global-markets",
    "S&P 500": "global-markets",
    NASDAQ: "global-markets",
    "RUSSELL 2000": "global-markets",
    VIX: "global-markets",
    "NIKKEI 225": "global-markets",
    "HANG SENG": "global-markets",
    "SHANGHAI COMPOSITE": "global-markets",
    KOSPI: "global-markets",
    DAX: "global-markets",
    "FTSE 100": "global-markets",
    "CAC 40": "global-markets",
  };

  const targetView = detailTabMap[quote.symbol] ?? "charts";

  return (
    <div className="fixed inset-0 z-50 flex justify-end bg-black/60 backdrop-blur-xs" onClick={onClose}>
      <div
        className="flex h-full w-full max-w-md flex-col border-l border-terminal-border bg-terminal-panel p-5 shadow-2xl overflow-y-auto"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-start justify-between border-b border-terminal-border pb-4">
          <div>
            <div className="flex items-center gap-2">
              <h2 className="text-base font-bold text-white">{quote.symbol}</h2>
              <span className="rounded bg-slate-800 px-2 py-0.5 text-xs text-slate-300">{quote.exchange}</span>
              <SessionBadge session={quote.session_status} />
            </div>
            <p className="mt-1 text-xs text-slate-400">{quote.display_name}</p>
          </div>
          <button
            onClick={onClose}
            className="rounded p-1 text-slate-400 hover:bg-slate-800 hover:text-white"
            aria-label="Close detail drawer"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <div className="mt-4 rounded-lg border border-terminal-border bg-terminal-card p-4">
          <div className="flex items-baseline justify-between">
            <span className="font-mono text-2xl font-bold tabular-nums text-white">
              {quote.last_price !== null ? formatNum(quote.last_price) : "—"}
            </span>
            <span
              className={`font-mono text-sm font-semibold tabular-nums ${
                quote.direction === "BULLISH"
                  ? "text-emerald-400"
                  : quote.direction === "BEARISH"
                    ? "text-rose-400"
                    : "text-slate-400"
              }`}
            >
              {quote.change !== null ? `${quote.change >= 0 ? "+" : ""}${formatNum(quote.change)} ` : ""}
              {quote.change_percent !== null
                ? `(${quote.change_percent >= 0 ? "+" : ""}${quote.change_percent.toFixed(2)}%)`
                : "—"}
            </span>
          </div>
          <div className="mt-3 flex items-center justify-between">
            <DataStatusBadge status={quote.status} delaySeconds={quote.data_delay_seconds} />
            <span className="font-mono text-[11px] text-slate-400">
              Updated: {formatTimestamp(quote.timestamp)}
            </span>
          </div>
        </div>

        <div className="mt-4 grid grid-cols-2 gap-3 text-xs">
          {[
            ["Previous Close", formatNum(quote.previous_close)],
            ["Open", formatNum(quote.open_price)],
            ["Day High", formatNum(quote.high_price)],
            ["Day Low", formatNum(quote.low_price)],
            ["Volume", quote.volume !== null ? formatNum(quote.volume, 0) : "—"],
            ["Turnover", quote.turnover !== null ? formatNum(quote.turnover, 2) : "—"],
            ["52W High", formatNum(quote.week_52_high)],
            ["52W Low", formatNum(quote.week_52_low)],
            ["P/E Ratio", formatNum(quote.pe)],
            ["P/B Ratio", formatNum(quote.pb)],
            ["Dividend Yield", quote.dividend_yield !== null ? `${quote.dividend_yield.toFixed(2)}%` : "—"],
            ["Provider", quote.provider],
          ].map(([label, val]) => (
            <div key={label} className="rounded border border-slate-800/80 bg-slate-900/50 p-2.5">
              <div className="text-[11px] text-slate-500">{label}</div>
              <div className="mt-0.5 font-mono text-xs font-medium tabular-nums text-slate-200">{val}</div>
            </div>
          ))}
        </div>

        {quote.volume_source_note && (
          <div className="mt-3 rounded border border-amber-500/25 bg-amber-500/10 p-2.5 text-[11px] text-amber-300">
            Volume note: {quote.volume_source_note}
          </div>
        )}

        {quote.missing_reason && (
          <div className="mt-3 rounded border border-rose-500/25 bg-rose-500/10 p-3 text-xs text-rose-300">
            {quote.missing_reason}
          </div>
        )}

        <div className="mt-auto flex flex-col gap-2 pt-5">
          <button
            onClick={() => {
              onNavigate(targetView);
              onClose();
            }}
            className="flex w-full items-center justify-center gap-2 rounded-md bg-emerald-600 px-3 py-2 text-xs font-semibold text-white hover:bg-emerald-500"
          >
            <LineChart className="h-4 w-4" />
            Open Detailed Regional / Market Section
          </button>
          <button
            onClick={() => {
              onNavigate("charts", quote.symbol);
              onClose();
            }}
            className="flex w-full items-center justify-center gap-2 rounded-md border border-terminal-border bg-terminal-card px-3 py-2 text-xs font-medium text-slate-200 hover:bg-slate-800"
          >
            Open Chart Terminal
          </button>
          {quote.verification_url && (
            <a
              href={quote.verification_url}
              target="_blank"
              rel="noopener noreferrer"
              className="flex w-full items-center justify-center gap-1.5 rounded-md border border-slate-800 px-3 py-2 text-xs text-sky-400 hover:bg-slate-900"
            >
              Verify on Official Exchange / Reference <ExternalLink className="h-3.5 w-3.5" />
            </a>
          )}
        </div>
      </div>
    </div>
  );
};
