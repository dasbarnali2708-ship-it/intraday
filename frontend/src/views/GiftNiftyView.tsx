import React from "react";
import { AlertCircle, ExternalLink } from "lucide-react";
import { formatNum, formatTimestamp } from "../components/QuoteCard";
import { DataStatusBadge, SessionBadge } from "../components/StatusBadges";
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
          <div className="flex items-center gap-2">
            <DataStatusBadge status={q.status} delaySeconds={q.data_delay_seconds} />
            <a
              href={q.verification_url ?? "https://www.nseix.com/"}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex items-center gap-1 rounded border border-terminal-border bg-terminal-card px-2.5 py-1.5 text-xs text-sky-400 hover:bg-slate-800"
            >
              NSE IX Verify <ExternalLink className="h-3.5 w-3.5" />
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

        <div className="mt-4 flex items-start gap-2 rounded border border-sky-500/25 bg-sky-500/10 p-3 text-xs text-sky-200">
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-sky-400" />
          <div>{data.disclaimer}</div>
        </div>

        {q.missing_reason && (
          <div className="mt-3 rounded border border-rose-500/25 bg-rose-500/10 p-3 text-xs text-rose-300">
            {q.missing_reason}
          </div>
        )}
      </div>
    </div>
  );
};
