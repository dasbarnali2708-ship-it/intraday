import React from "react";
import { BrainCircuit } from "lucide-react";
import type { CombinedAnalysisSummary } from "../types/market";

export const CombinedAnalysisPanel: React.FC<{ summary: CombinedAnalysisSummary | null }> = ({ summary }) => {
  if (!summary) {
    return (
      <div className="rounded-lg border border-terminal-border bg-terminal-card p-3.5 text-xs text-slate-400">
        <div className="flex items-center gap-2 font-bold uppercase tracking-wider text-slate-200">
          <BrainCircuit className="h-4 w-4 text-sky-400" />
          Combined SMC + Technical Panel
        </div>
        <p className="mt-2">Load live candles or import an OHLCV dataset to compute causal SMC + Technical analysis.</p>
      </div>
    );
  }

  const finalColor =
    summary.final_analysis.includes("BULLISH")
      ? "border-emerald-500/40 bg-emerald-500/15 text-emerald-300"
      : summary.final_analysis.includes("BEARISH")
        ? "border-rose-500/40 bg-rose-500/15 text-rose-300"
        : "border-slate-600 bg-slate-800 text-slate-200";

  const rows: [string, string][] = [
    ["MARKET STRUCTURE", summary.market_structure],
    ["EMA TREND", summary.ema_trend],
    ["RSI MOMENTUM", summary.rsi_momentum],
    ["VOLUME", summary.volume],
    ["BOS", summary.bos_status],
    ["CHoCH", summary.choch_status],
    ["ORDER BLOCK", summary.order_block_summary],
    ["FVG", summary.fvg_summary],
    ["LIQUIDITY", summary.liquidity_summary],
    ["SUPPORT", summary.nearest_support !== null ? summary.nearest_support.toFixed(2) : "—"],
    ["RESISTANCE", summary.nearest_resistance !== null ? summary.nearest_resistance.toFixed(2) : "—"],
    ["PREMIUM/DISCOUNT", summary.premium_discount],
  ];

  return (
    <div className="rounded-lg border border-terminal-border bg-terminal-card p-3.5 space-y-3">
      <div className="flex items-center justify-between border-b border-slate-800 pb-2">
        <div className="flex items-center gap-1.5">
          <BrainCircuit className="h-4 w-4 text-sky-400" />
          <h3 className="text-xs font-bold uppercase tracking-wider text-white">SMC + Technical</h3>
        </div>
        <span className={`rounded border px-2 py-0.5 text-[10px] font-bold ${finalColor}`}>
          {summary.final_analysis}
        </span>
      </div>

      <div className="divide-y divide-slate-800/70 text-[11px]">
        {rows.map(([label, val]) => (
          <div key={label} className="flex items-start justify-between gap-2 py-1.5">
            <span className="shrink-0 font-semibold text-slate-500">{label}</span>
            <span className="text-right font-mono text-slate-200">{val}</span>
          </div>
        ))}
      </div>

      {summary.explanation_points.length > 0 && (
        <div className="border-t border-slate-800 pt-2">
          <div className="text-[10px] font-semibold uppercase tracking-wider text-slate-400">Causal Rationale</div>
          <ul className="mt-1 space-y-1 text-[11px] text-slate-300">
            {summary.explanation_points.map((pt) => (
              <li key={pt}>• {pt}</li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
};
