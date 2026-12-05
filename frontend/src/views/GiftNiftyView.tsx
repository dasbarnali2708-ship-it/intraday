import React from "react";
import { AlertCircle, ExternalLink } from "lucide-react";
import { formatNum, formatTimestamp } from "../components/QuoteCard";
import { DataStatusBadge, SessionBadge } from "../components/StatusBadges";
import { TradingViewWidget } from "../components/TradingViewWidget";
import type { GiftNiftyAnalysis } from "../types/market";

export const GiftNiftyView: React.FC<{ data: GiftNiftyAnalysis | null }> = ({ data }) => {
  if (!data) return <div className="text-sm text-slate-400">Loading GIFT NIFTY monitor...</div>;

  const q = data.quote;

  return (
    <div className="space-y-5">
      <div className="rounded-lg border border-terminal-border bg-terminal-panel p-5">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <div className="flex items-center gap-2">
              <h2 className="text-base font-bold text-white">GIFT NIFTY Dedicated Monitor</h2>
              <SessionBadge session={q.session_status} />
            </div>
            <p className="mt-1 text-xs text-slate-400">
              Offshore NSE IX index futures reference compared against previous NSE NIFTY 50 close.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <DataStatusBadge status={q.status} delaySeconds={q.data_delay_seconds} />
            <a
              href="https://in.tradingview.com/symbols/NSEIX-NIFTY1!/"
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex items-center gap-1 rounded border border-terminal-border bg-terminal-card px-2.5 py-1.5 text-xs text-sky-400 hover:bg-slate-800"
            >
              TradingView <ExternalLink className="h-3.5 w-3.5" />
            </a>
            <a
              href="https://groww.in/indices/global-indices/sgx-nifty"
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex items-center gap-1 rounded border border-terminal-border bg-terminal-card px-2.5 py-1.5 text-xs text-emerald-400 hover:bg-slate-800"
            >
              Groww <ExternalLink className="h-3.5 w-3.5" />
            </a>
            <a
              href="https://giftnifty.org/"
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex items-center gap-1 rounded border border-terminal-border bg-terminal-card px-2.5 py-1.5 text-xs text-amber-300 hover:bg-slate-800"
            >
              GiftNifty.org <ExternalLink className="h-3.5 w-3.5" />
            </a>
            <a
              href={q.verification_url ?? "https://www.nseix.com/"}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex items-center gap-1 rounded border border-terminal-border bg-terminal-card px-2.5 py-1.5 text-xs text-slate-300 hover:bg-slate-800"
            >
              NSE IX <ExternalLink className="h-3.5 w-3.5" />
            </a>
          </div>
        </div>

        <div className="mt-5 grid grid-cols-1 gap-4 sm:grid-cols-4">
          <div className="rounded-lg border border-slate-800 bg-terminal-card p-3.5">
            <div className="text-[11px] text-slate-500">Current / Last Value</div>
            <div className="mt-1 font-mono text-2xl font-bold tabular-nums text-white">
              {formatNum(q.last_price)}
            </div>
            <div className="mt-1 text-[11px] text-slate-400">Updated: {formatTimestamp(q.timestamp)}</div>
          </div>
          <div className="rounded-lg border border-slate-800 bg-terminal-card p-3.5">
            <div className="text-[11px] text-slate-500">GIFT NIFTY % Change</div>
            <div
              className={`mt-1 font-mono text-2xl font-bold tabular-nums ${
                (q.change_percent ?? 0) > 0
                  ? "text-emerald-400"
                  : (q.change_percent ?? 0) < 0
                    ? "text-rose-400"
                    : "text-slate-300"
              }`}
            >
              {q.change_percent !== null
                ? `${q.change_percent >= 0 ? "+" : ""}${q.change_percent.toFixed(2)}%`
                : "—"}
            </div>
            <div className="mt-1 text-[11px] text-slate-400">Prev Close: {formatNum(q.previous_close)}</div>
          </div>
          <div className="rounded-lg border border-slate-800 bg-terminal-card p-3.5">
            <div className="text-[11px] text-slate-500">vs NIFTY 50 Prev Close</div>
            <div className="mt-1 font-mono text-2xl font-bold tabular-nums text-white">
              {formatNum(data.nifty_previous_close)}
            </div>
            <div className="mt-1 text-[11px] text-slate-400">
              Implied Gap:{" "}
              {data.implied_gap_points !== null
                ? `${data.implied_gap_points >= 0 ? "+" : ""}${data.implied_gap_points} pts (${data.implied_gap_percent}%)`
                : "—"}
            </div>
          </div>
          <div className="rounded-lg border border-slate-800 bg-terminal-card p-3.5">
            <div className="text-[11px] text-slate-500">Opening Indication</div>
            <div className="mt-1 text-lg font-bold text-sky-300">
              {data.opening_indication.replace(/_/g, " ")}
            </div>
            <div className="mt-1 text-[11px] text-slate-400">Direction: {q.direction}</div>
          </div>
        </div>

        {q.last_price === null && (
          <div className="mt-4 rounded-lg border border-slate-800 bg-terminal-card p-3">
            <div className="mb-2 flex items-center justify-between text-xs text-slate-300">
              <span className="font-semibold">Live GIFT NIFTY Feed (TradingView Official Embed · NSEIX:NIFTY1!)</span>
              <span className="text-[11px] text-slate-400">Timezone: IST (Asia/Kolkata)</span>
            </div>
            <TradingViewWidget mode="symbol-info" symbol="NSEIX:NIFTY1!" />
          </div>
        )}

        <div className="mt-4 rounded-lg border border-slate-800 bg-terminal-card p-3">
          <div className="mb-2 text-xs font-semibold text-slate-300">
            GIFT NIFTY Futures Chart (5m · IST)
          </div>
          <TradingViewWidget mode="advanced-chart" symbol="NSEIX:NIFTY1!" height={460} />
        </div>

        <div className="mt-4 flex items-start gap-2 rounded border border-sky-500/25 bg-sky-500/10 p-3 text-xs text-sky-200">
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-sky-400" />
          <div>{data.disclaimer}</div>
        </div>
      </div>
    </div>
  );
};
