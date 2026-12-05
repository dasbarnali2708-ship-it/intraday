import React from "react";
import { SlidersHorizontal } from "lucide-react";
import type { ChartPreferences } from "../types/market";

interface ChartControlPanelProps {
  preferences: ChartPreferences;
  onChange: (next: ChartPreferences) => void;
}

type ToggleKey =
  | "show_ema_fast"
  | "show_ema_mid"
  | "show_ema_trend"
  | "show_rsi"
  | "show_volume"
  | "show_support"
  | "show_resistance"
  | "show_pdh_pdl"
  | "show_bos"
  | "show_choch"
  | "show_order_blocks"
  | "show_fvg"
  | "show_premium_discount"
  | "show_liquidity_sweep"
  | "show_bsl"
  | "show_ssl"
  | "show_equal_highs"
  | "show_equal_lows";

const TOGGLE_GROUPS: { group: string; items: { key: ToggleKey; label: string }[] }[] = [
  {
    group: "Technical Indicators",
    items: [
      { key: "show_ema_fast", label: "EMA 9" },
      { key: "show_ema_mid", label: "EMA 15" },
      { key: "show_ema_trend", label: "EMA 200" },
      { key: "show_rsi", label: "RSI" },
      { key: "show_volume", label: "Volume" },
    ],
  },
  {
    group: "Support & Resistance",
    items: [
      { key: "show_support", label: "Support" },
      { key: "show_resistance", label: "Resistance" },
      { key: "show_pdh_pdl", label: "Prev Day High/Low" },
    ],
  },
  {
    group: "SMC & Liquidity (Phases 6–7)",
    items: [
      { key: "show_bos", label: "BOS" },
      { key: "show_choch", label: "CHoCH" },
      { key: "show_order_blocks", label: "Order Blocks" },
      { key: "show_fvg", label: "FVG" },
      { key: "show_premium_discount", label: "Premium/Discount" },
      { key: "show_liquidity_sweep", label: "Liquidity Sweep" },
      { key: "show_bsl", label: "Buy-Side Liquidity" },
      { key: "show_ssl", label: "Sell-Side Liquidity" },
      { key: "show_equal_highs", label: "Equal Highs" },
      { key: "show_equal_lows", label: "Equal Lows" },
    ],
  },
];

export const ChartControlPanel: React.FC<ChartControlPanelProps> = ({ preferences, onChange }) => {
  const toggle = (key: ToggleKey) => {
    onChange({ ...preferences, [key]: !preferences[key] });
  };

  const applyPreset = (mode: "CLEAN" | "FULL") => {
    const full = mode === "FULL";
    onChange({
      ...preferences,
      show_ema_fast: true,
      show_ema_mid: true,
      show_ema_trend: true,
      show_rsi: true,
      show_volume: true,
      show_support: true,
      show_resistance: true,
      show_pdh_pdl: true,
      show_bos: true,
      show_liquidity_sweep: true,
      show_choch: full,
      show_order_blocks: full,
      show_fvg: full,
      show_premium_discount: full,
      show_bsl: full,
      show_ssl: full,
      show_equal_highs: full,
      show_equal_lows: full,
    });
  };

  return (
    <div className="rounded-lg border border-terminal-border bg-terminal-card p-3.5 space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-800 pb-2">
        <div className="flex items-center gap-2">
          <SlidersHorizontal className="h-4 w-4 text-emerald-400" />
          <h3 className="text-xs font-bold uppercase tracking-wider text-white">Chart Control Panel</h3>
        </div>
        <div className="flex gap-1">
          <button
            onClick={() => applyPreset("CLEAN")}
            className="rounded border border-emerald-500/40 bg-emerald-500/15 px-2 py-0.5 text-[10px] font-semibold text-emerald-300 hover:bg-emerald-500/25"
          >
            Clean View
          </button>
          <button
            onClick={() => applyPreset("FULL")}
            className="rounded border border-slate-700 bg-slate-800 px-2 py-0.5 text-[10px] font-semibold text-slate-300 hover:text-white"
          >
            Full SMC
          </button>
        </div>
      </div>

      {TOGGLE_GROUPS.map((grp) => (
        <div key={grp.group} className="space-y-1.5">
          <div className="text-[10px] font-semibold uppercase tracking-wider text-slate-400">{grp.group}</div>
          <div className="flex flex-wrap gap-1.5">
            {grp.items.map((item) => {
              const active = preferences[item.key];
              return (
                <button
                  key={item.key}
                  onClick={() => toggle(item.key)}
                  className={`rounded border px-2 py-1 text-[11px] font-medium transition-colors ${
                    active
                      ? "border-emerald-500/40 bg-emerald-500/15 text-emerald-300"
                      : "border-slate-800 bg-slate-900/70 text-slate-400 hover:text-slate-200"
                  }`}
                >
                  {item.label}
                </button>
              );
            })}
          </div>
        </div>
      ))}

      {/* Custom Colors & Indicator Parameters */}
      <div className="space-y-2 border-t border-slate-800 pt-3">
        <div className="text-[10px] font-semibold uppercase tracking-wider text-slate-400">
          EMA Colors & Indicator Periods
        </div>
        <div className="grid grid-cols-3 gap-2 text-[11px]">
          <label className="flex items-center justify-between rounded border border-slate-800 bg-slate-900/70 px-2 py-1">
            <span className="text-slate-400">Fast</span>
            <input
              type="color"
              value={preferences.ema_fast_color}
              onChange={(e) => onChange({ ...preferences, ema_fast_color: e.target.value })}
              className="h-5 w-6 cursor-pointer bg-transparent border-0"
            />
          </label>
          <label className="flex items-center justify-between rounded border border-slate-800 bg-slate-900/70 px-2 py-1">
            <span className="text-slate-400">Mid</span>
            <input
              type="color"
              value={preferences.ema_mid_color}
              onChange={(e) => onChange({ ...preferences, ema_mid_color: e.target.value })}
              className="h-5 w-6 cursor-pointer bg-transparent border-0"
            />
          </label>
          <label className="flex items-center justify-between rounded border border-slate-800 bg-slate-900/70 px-2 py-1">
            <span className="text-slate-400">Trend</span>
            <input
              type="color"
              value={preferences.ema_trend_color}
              onChange={(e) => onChange({ ...preferences, ema_trend_color: e.target.value })}
              className="h-5 w-6 cursor-pointer bg-transparent border-0"
            />
          </label>
        </div>

        <div className="grid grid-cols-2 gap-2 text-[11px]">
          <label className="space-y-0.5">
            <span className="text-slate-500">EMA Fast Period</span>
            <input
              type="number"
              min={2}
              max={100}
              value={preferences.params.ema_fast_period}
              onChange={(e) =>
                onChange({
                  ...preferences,
                  params: { ...preferences.params, ema_fast_period: Math.max(2, Number(e.target.value) || 9) },
                })
              }
              className="w-full rounded border border-slate-700 bg-slate-900 px-2 py-1 font-mono text-white"
            />
          </label>
          <label className="space-y-0.5">
            <span className="text-slate-500">EMA Mid Period</span>
            <input
              type="number"
              min={2}
              max={200}
              value={preferences.params.ema_mid_period}
              onChange={(e) =>
                onChange({
                  ...preferences,
                  params: { ...preferences.params, ema_mid_period: Math.max(2, Number(e.target.value) || 15) },
                })
              }
              className="w-full rounded border border-slate-700 bg-slate-900 px-2 py-1 font-mono text-white"
            />
          </label>
          <label className="space-y-0.5">
            <span className="text-slate-500">EMA Trend Period</span>
            <input
              type="number"
              min={10}
              max={500}
              value={preferences.params.ema_trend_period}
              onChange={(e) =>
                onChange({
                  ...preferences,
                  params: { ...preferences.params, ema_trend_period: Math.max(10, Number(e.target.value) || 200) },
                })
              }
              className="w-full rounded border border-slate-700 bg-slate-900 px-2 py-1 font-mono text-white"
            />
          </label>
          <label className="space-y-0.5">
            <span className="text-slate-500">RSI Period</span>
            <input
              type="number"
              min={2}
              max={50}
              value={preferences.params.rsi_period}
              onChange={(e) =>
                onChange({
                  ...preferences,
                  params: { ...preferences.params, rsi_period: Math.max(2, Number(e.target.value) || 14) },
                })
              }
              className="w-full rounded border border-slate-700 bg-slate-900 px-2 py-1 font-mono text-white"
            />
          </label>
        </div>
      </div>
    </div>
  );
};
