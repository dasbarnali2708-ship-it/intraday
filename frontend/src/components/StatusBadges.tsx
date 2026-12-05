import React from "react";
import type { DataStatus, GlobalSentiment, MarketSessionStatus } from "../types/market";

export const DataStatusBadge: React.FC<{ status: DataStatus; delaySeconds?: number | null }> = ({
  status,
  delaySeconds,
}) => {
  const styles: Record<DataStatus, string> = {
    "LIVE DATA": "bg-emerald-500/15 text-emerald-400 border-emerald-500/30",
    "DELAYED DATA": "bg-amber-500/15 text-amber-400 border-amber-500/30",
    "DEMO DATA": "bg-purple-500/15 text-purple-300 border-purple-500/30",
    "MARKET CLOSED": "bg-slate-700/40 text-slate-300 border-slate-600/40",
    "DATA UNAVAILABLE": "bg-rose-500/10 text-rose-300 border-rose-500/25",
  };
  return (
    <span
      className={`inline-flex items-center gap-1 rounded border px-1.5 py-0.5 text-[10px] font-semibold tracking-wide ${styles[status]}`}
    >
      <span
        className={`h-1.5 w-1.5 rounded-full ${
          status === "LIVE DATA"
            ? "bg-emerald-400 animate-pulse"
            : status === "DELAYED DATA"
              ? "bg-amber-400"
              : status === "DEMO DATA"
                ? "bg-purple-400"
                : status === "MARKET CLOSED"
                  ? "bg-slate-400"
                  : "bg-rose-400"
        }`}
      />
      {status}
      {status === "DELAYED DATA" && delaySeconds ? ` (${delaySeconds}s)` : ""}
    </span>
  );
};

export const SessionBadge: React.FC<{ session: MarketSessionStatus }> = ({ session }) => {
  const styles: Record<MarketSessionStatus, string> = {
    LIVE: "text-emerald-400 bg-emerald-500/10 border-emerald-500/20",
    PRE_OPEN: "text-sky-400 bg-sky-500/10 border-sky-500/20",
    POST_CLOSE: "text-amber-300 bg-amber-500/10 border-amber-500/20",
    CLOSED: "text-slate-400 bg-slate-800/80 border-slate-700",
    HOLIDAY: "text-orange-300 bg-orange-500/10 border-orange-500/20",
  };
  return (
    <span className={`inline-flex rounded border px-1.5 py-0.5 text-[10px] font-medium ${styles[session]}`}>
      {session.replace("_", " ")}
    </span>
  );
};

export const SentimentBadge: React.FC<{ sentiment: GlobalSentiment }> = ({ sentiment }) => {
  const styles: Record<GlobalSentiment, string> = {
    POSITIVE: "bg-emerald-500/15 text-emerald-400 border-emerald-500/30",
    NEGATIVE: "bg-rose-500/15 text-rose-400 border-rose-500/30",
    MIXED: "bg-amber-500/15 text-amber-300 border-amber-500/30",
    UNAVAILABLE: "bg-slate-800 text-slate-400 border-slate-700",
  };
  return (
    <span className={`inline-flex items-center rounded border px-2.5 py-1 text-xs font-semibold ${styles[sentiment]}`}>
      GLOBAL SENTIMENT: {sentiment}
    </span>
  );
};
