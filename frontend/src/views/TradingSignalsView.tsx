import React, { useCallback, useEffect, useState } from "react";
import { CheckCircle2, ShieldAlert, Sparkles } from "lucide-react";
import { DataStatusBadge } from "../components/StatusBadges";
import { apiClient } from "../services/api";
import type { InstrumentMetadata, SetupRuleConfig, Timeframe, TradeSetup } from "../types/market";

const DEFAULT_RULES: SetupRuleConfig = {
  min_confirmations: 4,
  min_risk_reward: 1.5,
  require_market_bias_alignment: false,
  require_structure: true,
  require_liquidity_or_zone: false,
  require_ema_confirmation: true,
  require_rsi_momentum: false,
  require_volume_confirmation: false,
};

export const TradingSignalsView: React.FC<{ onOpenChart: (symbol: string) => void }> = ({ onOpenChart }) => {
  const [symbol, setSymbol] = useState("NIFTY 50");
  const [timeframe, setTimeframe] = useState<Timeframe>("5m");
  const [rules, setRules] = useState<SetupRuleConfig>(DEFAULT_RULES);
  const [instruments, setInstruments] = useState<InstrumentMetadata[]>([]);
  const [setup, setSetup] = useState<TradeSetup | null>(null);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    void apiClient.getInstruments().then(setInstruments).catch(() => {});
  }, []);

  const evaluate = useCallback(async () => {
    setLoading(true);
    try {
      const meta = instruments.find((i) => i.symbol === symbol);
      const res = await apiClient.evaluateTradeSetup({
        symbol,
        exchange: meta?.exchange ?? "NSE",
        timeframe,
        rules,
      });
      setSetup(res);
    } finally {
      setLoading(false);
    }
  }, [symbol, timeframe, rules, instruments]);

  useEffect(() => {
    void evaluate();
  }, [evaluate]);

  return (
    <div className="space-y-5">
      <section className="rounded-lg border border-terminal-border bg-terminal-panel p-4 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2">
            <Sparkles className="h-5 w-5 text-sky-400" />
            <div>
              <h2 className="text-sm font-bold text-white">Intraday Trade Setup Engine</h2>
              <p className="text-xs text-slate-400">
                Requires configurable structural, momentum, and R:R confirmations — returns NO TRADE when unmet.
              </p>
            </div>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <select
              value={symbol}
              onChange={(e) => setSymbol(e.target.value)}
              className="rounded border border-slate-700 bg-terminal-card px-2.5 py-1.5 text-xs font-semibold text-white"
            >
              {(instruments.length > 0 ? instruments : [{ symbol: "NIFTY 50", exchange: "NSE" }]).map((i) => (
                <option key={i.symbol} value={i.symbol}>
                  {i.symbol} ({i.exchange})
                </option>
              ))}
            </select>
            <select
              value={timeframe}
              onChange={(e) => setTimeframe(e.target.value as Timeframe)}
              className="rounded border border-slate-700 bg-terminal-card px-2.5 py-1.5 text-xs font-semibold text-white"
            >
              {(["1m", "3m", "5m", "15m", "30m", "1h", "1d"] as Timeframe[]).map((tf) => (
                <option key={tf} value={tf}>
                  {tf}
                </option>
              ))}
            </select>
            <button
              onClick={() => void evaluate()}
              disabled={loading}
              className="rounded bg-emerald-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-emerald-500 disabled:opacity-50"
            >
              {loading ? "Evaluating..." : "Evaluate Setup"}
            </button>
          </div>
        </div>

        {/* Configurable Rules */}
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-4 text-xs">
          <label className="space-y-1">
            <span className="text-slate-400">Min Confirmations</span>
            <input
              type="number"
              min={2}
              max={7}
              value={rules.min_confirmations}
              onChange={(e) => setRules((r) => ({ ...r, min_confirmations: Math.max(2, Number(e.target.value) || 4) }))}
              className="w-full rounded border border-slate-700 bg-terminal-card px-2 py-1 font-mono text-white"
            />
          </label>
          <label className="space-y-1">
            <span className="text-slate-400">Min Risk/Reward</span>
            <input
              type="number"
              min={1}
              max={5}
              step={0.1}
              value={rules.min_risk_reward}
              onChange={(e) => setRules((r) => ({ ...r, min_risk_reward: Math.max(1, Number(e.target.value) || 1.5) }))}
              className="w-full rounded border border-slate-700 bg-terminal-card px-2 py-1 font-mono text-white"
            />
          </label>
          <div className="col-span-2 flex flex-wrap items-end gap-1.5">
            {(
              [
                ["require_market_bias_alignment", "Require Market Bias"],
                ["require_structure", "Require SMC Structure"],
                ["require_liquidity_or_zone", "Require Sweep/OB"],
                ["require_ema_confirmation", "Require EMA 9/15"],
                ["require_rsi_momentum", "Require RSI"],
                ["require_volume_confirmation", "Require Volume"],
              ] as [keyof SetupRuleConfig, string][]
            ).map(([k, label]) => {
              const active = Boolean(rules[k]);
              return (
                <button
                  key={k}
                  onClick={() => setRules((p) => ({ ...p, [k]: !active }))}
                  className={`rounded border px-2 py-1 text-[11px] font-medium ${
                    active
                      ? "border-emerald-500/40 bg-emerald-500/15 text-emerald-300"
                      : "border-slate-800 bg-terminal-card text-slate-400"
                  }`}
                >
                  {label}
                </button>
              );
            })}
          </div>
        </div>
      </section>

      {setup && (
        <section className="rounded-lg border border-terminal-border bg-terminal-card p-5 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-800 pb-3">
            <div className="flex items-center gap-3">
              <span
                className={`rounded border px-3 py-1 text-sm font-bold ${
                  setup.direction === "BUY"
                    ? "border-emerald-500/40 bg-emerald-500/20 text-emerald-300"
                    : setup.direction === "SELL"
                      ? "border-rose-500/40 bg-rose-500/20 text-rose-300"
                      : "border-amber-500/40 bg-amber-500/15 text-amber-300"
                }`}
              >
                {setup.direction.replace("_", " ")}
              </span>
              <div>
                <div className="text-sm font-bold text-white">
                  {setup.instrument} ({setup.exchange}) · {setup.timeframe}
                </div>
                <DataStatusBadge status={setup.data_status} />
              </div>
            </div>
            <button
              onClick={() => onOpenChart(setup.instrument)}
              className="rounded border border-terminal-border bg-terminal-panel px-3 py-1.5 text-xs font-medium text-sky-400 hover:bg-slate-800"
            >
              Inspect on Chart →
            </button>
          </div>

          {setup.direction === "NO_TRADE" ? (
            <div className="flex items-start gap-2.5 rounded border border-amber-500/30 bg-amber-500/10 p-3.5 text-xs text-amber-200">
              <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-amber-400" />
              <div>
                <div className="font-bold">NO TRADE</div>
                <div className="mt-0.5">{setup.no_trade_reason}</div>
              </div>
            </div>
          ) : (
            <div className="grid grid-cols-2 gap-3 sm:grid-cols-4 lg:grid-cols-7 text-xs">
              {[
                ["Entry Zone", `${setup.entry_zone_low?.toFixed(2)} – ${setup.entry_zone_high?.toFixed(2)}`],
                ["Stop Loss", setup.stop_loss?.toFixed(2) ?? "—"],
                ["Target 1", setup.target_1?.toFixed(2) ?? "—"],
                ["Target 2", setup.target_2?.toFixed(2) ?? "—"],
                ["Target 3", setup.target_3?.toFixed(2) ?? "—"],
                ["Risk / Reward", setup.risk_reward ? `1 : ${setup.risk_reward.toFixed(2)}` : "—"],
                ["Invalidation", setup.invalidation_level?.toFixed(2) ?? "—"],
              ].map(([label, val]) => (
                <div key={label} className="rounded border border-slate-800 bg-slate-900/70 p-2.5">
                  <div className="text-[10px] text-slate-500">{label}</div>
                  <div className="mt-0.5 font-mono font-bold text-white">{val}</div>
                </div>
              ))}
            </div>
          )}

          {setup.confirmation_factors.length > 0 && (
            <div>
              <div className="text-[11px] font-semibold uppercase text-slate-400">Confirmation Factors</div>
              <div className="mt-1.5 flex flex-wrap gap-1.5">
                {setup.confirmation_factors.map((f) => (
                  <span
                    key={f}
                    className="inline-flex items-center gap-1 rounded border border-emerald-500/30 bg-emerald-500/10 px-2 py-0.5 text-[11px] text-emerald-300"
                  >
                    <CheckCircle2 className="h-3 w-3" /> {f}
                  </span>
                ))}
              </div>
            </div>
          )}
        </section>
      )}
    </div>
  );
};
