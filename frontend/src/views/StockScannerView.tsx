import React, { useCallback, useEffect, useState } from "react";
import { CandlestickChart, Filter, Radar } from "lucide-react";
import { DataStatusBadge } from "../components/StatusBadges";
import { apiClient } from "../services/api";
import type { ScannerCategory, ScannerFilterCriteria, ScannerResponse, Timeframe } from "../types/market";

const CATEGORIES: { id: ScannerCategory; label: string }[] = [
  { id: "ALL", label: "All Setups" },
  { id: "BULLISH", label: "Bullish" },
  { id: "BEARISH", label: "Bearish" },
  { id: "LIQUIDITY_SWEEP", label: "Liquidity Sweep" },
  { id: "HIGH_MOMENTUM", label: "High Momentum" },
  { id: "VOLUME_BREAKOUT", label: "Volume Breakout" },
  { id: "SMC_BREAKOUT", label: "SMC Breakout" },
  { id: "REVERSAL", label: "Reversal" },
];

const INITIAL_FILTERS: ScannerFilterCriteria = {
  exchange: "ALL",
  timeframe: "5m",
  category: "ALL",
  ema_crossover: null,
  ema_200_position: null,
  rsi_min: null,
  rsi_max: null,
  min_relative_volume: null,
  require_volume_breakout: false,
  require_vwap_breakout: null,
  require_bos: false,
  require_choch: false,
  require_bsl_sweep: false,
  require_ssl_sweep: false,
  require_ob_reaction: false,
  require_fvg_reaction: false,
  require_support_breakdown: false,
  require_resistance_breakout: false,
  require_pdh_breakout: false,
  require_pdl_breakdown: false,
};

export const StockScannerView: React.FC<{ onOpenChart: (symbol: string) => void }> = ({ onOpenChart }) => {
  const [filters, setFilters] = useState<ScannerFilterCriteria>(INITIAL_FILTERS);
  const [result, setResult] = useState<ScannerResponse | null>(null);
  const [loading, setLoading] = useState(false);

  const runScan = useCallback(async (f: ScannerFilterCriteria) => {
    setLoading(true);
    try {
      const res = await apiClient.runScanner(f);
      setResult(res);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void runScan(filters);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const boolFilterChips: { key: keyof ScannerFilterCriteria; label: string }[] = [
    { key: "require_volume_breakout", label: "Volume Breakout" },
    { key: "require_bos", label: "BOS" },
    { key: "require_choch", label: "CHoCH" },
    { key: "require_bsl_sweep", label: "BSL Sweep" },
    { key: "require_ssl_sweep", label: "SSL Sweep" },
    { key: "require_ob_reaction", label: "Order Block Reaction" },
    { key: "require_fvg_reaction", label: "FVG Reaction" },
    { key: "require_resistance_breakout", label: "Resistance Breakout" },
    { key: "require_support_breakdown", label: "Support Breakdown" },
    { key: "require_pdh_breakout", label: "PDH Breakout" },
    { key: "require_pdl_breakdown", label: "PDL Breakdown" },
  ];

  return (
    <div className="space-y-5">
      <section className="rounded-lg border border-terminal-border bg-terminal-panel p-4 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2">
            <Radar className="h-5 w-5 text-emerald-400" />
            <div>
              <h2 className="text-sm font-bold text-white">NSE & BSE Intraday Stock Scanner</h2>
              <p className="text-xs text-slate-400">
                Powered by the exact same Indicator, SMC, and Liquidity Sweep engine as the main chart.
              </p>
            </div>
          </div>
          <button
            onClick={() => void runScan(filters)}
            disabled={loading}
            className="inline-flex items-center gap-1.5 rounded bg-emerald-600 px-3.5 py-1.5 text-xs font-semibold text-white hover:bg-emerald-500 disabled:opacity-50"
          >
            <Filter className="h-3.5 w-3.5" />
            {loading ? "Scanning..." : "Run Scanner"}
          </button>
        </div>

        {/* Categories */}
        <div className="flex flex-wrap gap-1.5">
          {CATEGORIES.map((cat) => (
            <button
              key={cat.id}
              onClick={() => setFilters((prev) => ({ ...prev, category: cat.id }))}
              className={`rounded border px-2.5 py-1 text-xs font-medium ${
                filters.category === cat.id
                  ? "border-emerald-500/40 bg-emerald-500/15 text-emerald-300"
                  : "border-slate-800 bg-terminal-card text-slate-400 hover:text-white"
              }`}
            >
              {cat.label}
            </button>
          ))}
        </div>

        {/* Parameter Filters */}
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-5 text-xs">
          <label className="space-y-1">
            <span className="text-[11px] text-slate-400">Exchange</span>
            <select
              value={filters.exchange}
              onChange={(e) => setFilters((p) => ({ ...p, exchange: e.target.value as "ALL" | "NSE" | "BSE" }))}
              className="w-full rounded border border-slate-700 bg-terminal-card px-2 py-1.5 text-white"
            >
              <option value="ALL">NSE + BSE</option>
              <option value="NSE">NSE Only</option>
              <option value="BSE">BSE Only</option>
            </select>
          </label>
          <label className="space-y-1">
            <span className="text-[11px] text-slate-400">Timeframe</span>
            <select
              value={filters.timeframe}
              onChange={(e) => setFilters((p) => ({ ...p, timeframe: e.target.value as Timeframe }))}
              className="w-full rounded border border-slate-700 bg-terminal-card px-2 py-1.5 text-white"
            >
              {(["1m", "3m", "5m", "15m", "30m", "1h", "1d"] as Timeframe[]).map((tf) => (
                <option key={tf} value={tf}>
                  {tf}
                </option>
              ))}
            </select>
          </label>
          <label className="space-y-1">
            <span className="text-[11px] text-slate-400">EMA 9/15 Cross</span>
            <select
              value={filters.ema_crossover ?? ""}
              onChange={(e) =>
                setFilters((p) => ({
                  ...p,
                  ema_crossover: (e.target.value || null) as "BULLISH" | "BEARISH" | null,
                }))
              }
              className="w-full rounded border border-slate-700 bg-terminal-card px-2 py-1.5 text-white"
            >
              <option value="">Any</option>
              <option value="BULLISH">EMA 9 &gt; 15</option>
              <option value="BEARISH">EMA 9 &lt; 15</option>
            </select>
          </label>
          <label className="space-y-1">
            <span className="text-[11px] text-slate-400">EMA 200 Filter</span>
            <select
              value={filters.ema_200_position ?? ""}
              onChange={(e) =>
                setFilters((p) => ({
                  ...p,
                  ema_200_position: (e.target.value || null) as "ABOVE" | "BELOW" | null,
                }))
              }
              className="w-full rounded border border-slate-700 bg-terminal-card px-2 py-1.5 text-white"
            >
              <option value="">Any</option>
              <option value="ABOVE">Above EMA 200</option>
              <option value="BELOW">Below EMA 200</option>
            </select>
          </label>
          <label className="space-y-1">
            <span className="text-[11px] text-slate-400">VWAP Breakout</span>
            <select
              value={filters.require_vwap_breakout ?? ""}
              onChange={(e) =>
                setFilters((p) => ({
                  ...p,
                  require_vwap_breakout: (e.target.value || null) as "ABOVE" | "BELOW" | null,
                }))
              }
              className="w-full rounded border border-slate-700 bg-terminal-card px-2 py-1.5 text-white"
            >
              <option value="">Any</option>
              <option value="ABOVE">Above VWAP</option>
              <option value="BELOW">Below VWAP</option>
            </select>
          </label>
        </div>

        {/* Structural & Liquidity Toggles */}
        <div className="flex flex-wrap gap-1.5">
          {boolFilterChips.map((chip) => {
            const active = Boolean(filters[chip.key]);
            return (
              <button
                key={chip.key}
                onClick={() => setFilters((p) => ({ ...p, [chip.key]: !active }))}
                className={`rounded border px-2 py-1 text-[11px] font-medium ${
                  active
                    ? "border-sky-500/40 bg-sky-500/15 text-sky-300"
                    : "border-slate-800 bg-slate-900/70 text-slate-400 hover:text-white"
                }`}
              >
                {chip.label}
              </button>
            );
          })}
        </div>
      </section>

      {/* Results Table */}
      <section className="rounded-lg border border-terminal-border bg-terminal-card p-4">
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-800 pb-3 text-xs">
          <span className="font-bold text-white">
            Scan Results ({result?.matched_count ?? 0} matched / {result?.available_count ?? 0} with data /{" "}
            {result?.total_scanned ?? 0} scanned)
          </span>
          {result && result.unavailable_symbols.length > 0 && (
            <span className="text-[11px] text-amber-300">
              Data unavailable (unconfigured feed): {result.unavailable_symbols.join(", ")}
            </span>
          )}
        </div>

        {!result || result.results.length === 0 ? (
          <p className="py-6 text-center text-xs text-slate-400">
            No matching equities found with current data & filter criteria. Configure an authorized broker/vendor feed
            in `.env` to stream NSE/BSE equity candles.
          </p>
        ) : (
          <div className="mt-3 overflow-x-auto">
            <table className="w-full min-w-[760px] text-left text-xs">
              <thead>
                <tr className="border-b border-slate-800 text-[11px] uppercase text-slate-400">
                  <th className="py-2 pr-3">Symbol</th>
                  <th className="py-2 pr-3">Price</th>
                  <th className="py-2 pr-3">VWAP</th>
                  <th className="py-2 pr-3">RSI</th>
                  <th className="py-2 pr-3">RVOL</th>
                  <th className="py-2 pr-3">Structure</th>
                  <th className="py-2 pr-3">Bias</th>
                  <th className="py-2 pr-3">Signals</th>
                  <th className="py-2">Chart</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/70">
                {result.results.map((hit) => (
                  <tr
                    key={`${hit.exchange}-${hit.symbol}`}
                    onClick={() => onOpenChart(hit.symbol)}
                    className="cursor-pointer hover:bg-slate-800/40"
                  >
                    <td className="py-2.5 pr-3">
                      <div className="font-bold text-white">{hit.symbol}</div>
                      <DataStatusBadge status={hit.status} />
                    </td>
                    <td className="py-2.5 pr-3 font-mono text-slate-200">{hit.last_price?.toFixed(2) ?? "—"}</td>
                    <td className="py-2.5 pr-3 font-mono text-slate-300">{hit.vwap?.toFixed(2) ?? "—"}</td>
                    <td className="py-2.5 pr-3 font-mono text-slate-300">{hit.rsi?.toFixed(1) ?? "—"}</td>
                    <td className="py-2.5 pr-3 font-mono text-slate-300">{hit.relative_volume?.toFixed(2) ?? "—"}</td>
                    <td className="py-2.5 pr-3 font-semibold text-slate-200">{hit.market_structure}</td>
                    <td className="py-2.5 pr-3 font-semibold text-emerald-300">{hit.combined_bias}</td>
                    <td className="py-2.5 pr-3 text-[11px] text-slate-300">{hit.matched_signals.join(" · ")}</td>
                    <td className="py-2.5">
                      <span className="inline-flex items-center gap-1 rounded border border-emerald-500/40 bg-emerald-500/15 px-2 py-1 text-[11px] font-semibold text-emerald-300">
                        <CandlestickChart className="h-3.5 w-3.5" /> Open
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  );
};
