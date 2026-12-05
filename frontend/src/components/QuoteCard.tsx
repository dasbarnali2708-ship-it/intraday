import React from "react";
import { ArrowDownRight, ArrowUpRight, ExternalLink, Minus } from "lucide-react";
import type { NormalizedQuote } from "../types/market";
import { formatIstTime } from "../utils/time";
import { DataStatusBadge, SessionBadge } from "./StatusBadges";

export function formatNum(val: number | null | undefined, decimals = 2): string {
  if (val === null || val === undefined || Number.isNaN(val)) return "—";
  return val.toLocaleString("en-IN", {
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals,
  });
}

export function formatTimestamp(ts: string | null): string {
  return formatIstTime(ts, true);
}

interface QuoteCardProps {
  quote: NormalizedQuote;
  compact?: boolean;
  onSelect?: (quote: NormalizedQuote) => void;
}

export const QuoteCard: React.FC<QuoteCardProps> = ({ quote, compact = false, onSelect }) => {
  const isBull = quote.direction === "BULLISH";
  const isBear = quote.direction === "BEARISH";
  const changeColor = isBull ? "text-emerald-400" : isBear ? "text-rose-400" : "text-slate-400";

  return (
    <div
      role={onSelect ? "button" : undefined}
      tabIndex={onSelect ? 0 : undefined}
      onClick={() => onSelect?.(quote)}
      onKeyDown={(e) => {
        if (onSelect && (e.key === "Enter" || e.key === " ")) {
          e.preventDefault();
          onSelect(quote);
        }
      }}
      className={`group rounded-lg border border-terminal-border bg-terminal-card p-3.5 transition-colors ${
        onSelect ? "cursor-pointer hover:border-slate-600 hover:bg-[#151e2e]" : ""
      }`}
    >
      <div className="flex items-start justify-between gap-2">
        <div className="min-w-0">
          <div className="flex items-center gap-1.5">
            <h3 className="truncate text-xs font-semibold tracking-wide text-slate-100">{quote.symbol}</h3>
            <span className="rounded bg-slate-800 px-1.5 py-0.5 text-[10px] font-medium text-slate-400">
              {quote.exchange}
            </span>
          </div>
          {!compact && <p className="mt-0.5 truncate text-[11px] text-slate-400">{quote.display_name}</p>}
        </div>
        <SessionBadge session={quote.session_status} />
      </div>

      <div className="mt-3 flex items-baseline justify-between gap-2">
        <span className="font-mono text-lg font-bold tabular-nums text-white">
          {quote.last_price !== null ? formatNum(quote.last_price) : "—"}
        </span>
        <div className={`flex items-center gap-0.5 font-mono text-xs font-semibold tabular-nums ${changeColor}`}>
          {isBull && <ArrowUpRight className="h-3.5 w-3.5" />}
          {isBear && <ArrowDownRight className="h-3.5 w-3.5" />}
          {!isBull && !isBear && <Minus className="h-3.5 w-3.5" />}
          <span>
            {quote.change_percent !== null
              ? `${quote.change_percent >= 0 ? "+" : ""}${quote.change_percent.toFixed(2)}%`
              : "—"}
          </span>
        </div>
      </div>

      {!compact && (
        <div className="mt-2.5 grid grid-cols-3 gap-1 border-t border-slate-800/80 pt-2 text-[10px] text-slate-400">
          <div>
            <span className="block text-slate-500">Prev Close</span>
            <span className="font-mono tabular-nums text-slate-300">{formatNum(quote.previous_close)}</span>
          </div>
          <div>
            <span className="block text-slate-500">High</span>
            <span className="font-mono tabular-nums text-slate-300">{formatNum(quote.high_price)}</span>
          </div>
          <div>
            <span className="block text-slate-500">Low</span>
            <span className="font-mono tabular-nums text-slate-300">{formatNum(quote.low_price)}</span>
          </div>
        </div>
      )}

      <div className="mt-2.5 flex flex-wrap items-center justify-between gap-1.5">
        <DataStatusBadge status={quote.status} delaySeconds={quote.data_delay_seconds} />
        <div className="flex items-center gap-2 text-[10px] text-slate-500">
          <span className="font-mono">{formatTimestamp(quote.timestamp)}</span>
          {quote.verification_url && (
            <a
              href={quote.verification_url}
              target="_blank"
              rel="noopener noreferrer"
              onClick={(e) => e.stopPropagation()}
              className="inline-flex items-center gap-0.5 text-sky-400 hover:text-sky-300"
              title="Open official verification source"
            >
              Verify <ExternalLink className="h-2.5 w-2.5" />
            </a>
          )}
        </div>
      </div>

      {quote.missing_reason && (
        <p className="mt-2 line-clamp-2 rounded bg-slate-900/70 px-2 py-1 text-[10px] text-slate-400">
          {quote.missing_reason}
        </p>
      )}
    </div>
  );
};
