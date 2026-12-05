import React, { useEffect, useState } from "react";
import { Calculator, Save, ShieldAlert } from "lucide-react";
import { apiClient } from "../services/api";
import type { ChargeSchedule, RiskCalculationResult, RiskLimitsConfig } from "../types/market";

export const RiskManagementView: React.FC = () => {
  const [capital, setCapital] = useState(100000);
  const [riskPct, setRiskPct] = useState(1.0);
  const [entryPrice, setEntryPrice] = useState(1000);
  const [stopLoss, setStopLoss] = useState(990);
  const [target, setTarget] = useState(1025);
  const [manualQty, setManualQty] = useState<string>("");
  const [exchange, setExchange] = useState<"NSE" | "BSE">("NSE");
  const [side, setSide] = useState<"BUY" | "SELL">("BUY");

  const [result, setResult] = useState<RiskCalculationResult | null>(null);
  const [calcError, setCalcError] = useState<string | null>(null);
  const [schedule, setSchedule] = useState<ChargeSchedule | null>(null);
  const [limits, setLimits] = useState<RiskLimitsConfig | null>(null);
  const [savedNotice, setSavedNotice] = useState<string | null>(null);

  useEffect(() => {
    void Promise.all([apiClient.getChargeSchedule(), apiClient.getRiskLimits()]).then(([s, l]) => {
      setSchedule(s);
      setLimits(l);
      setCapital(l.default_capital);
    });
  }, []);

  const handleCalculate = async () => {
    setCalcError(null);
    try {
      const res = await apiClient.calculateRisk({
        capital,
        risk_percent: riskPct,
        entry_price: entryPrice,
        stop_loss: stopLoss,
        target,
        quantity: manualQty ? Number(manualQty) : null,
        exchange,
        side,
      });
      setResult(res);
    } catch (err) {
      setCalcError(err instanceof Error ? err.message : "Invalid risk parameters");
      setResult(null);
    }
  };

  useEffect(() => {
    void handleCalculate();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [capital, riskPct, entryPrice, stopLoss, target, manualQty, exchange, side]);

  const handleSaveSettings = async () => {
    if (!schedule || !limits) return;
    await Promise.all([apiClient.updateChargeSchedule(schedule), apiClient.updateRiskLimits(limits)]);
    setSavedNotice("Charge schedule & daily/per-trade risk limits saved.");
    await handleCalculate();
  };

  return (
    <div className="space-y-6">
      <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
        {/* Position Size & Charge Calculator */}
        <section className="lg:col-span-7 rounded-lg border border-terminal-border bg-terminal-panel p-4 space-y-4">
          <div className="flex items-center gap-2 border-b border-slate-800 pb-2.5">
            <Calculator className="h-4 w-4 text-emerald-400" />
            <h2 className="text-sm font-bold text-white">Position Size, R:R & NSE/BSE Charge Calculator</h2>
          </div>

          <div className="grid grid-cols-2 gap-3 sm:grid-cols-4 text-xs">
            <label className="space-y-1">
              <span className="text-slate-400">Side</span>
              <select
                value={side}
                onChange={(e) => setSide(e.target.value as "BUY" | "SELL")}
                className="w-full rounded border border-slate-700 bg-terminal-card px-2 py-1.5 text-white"
              >
                <option value="BUY">BUY (Long)</option>
                <option value="SELL">SELL (Short)</option>
              </select>
            </label>
            <label className="space-y-1">
              <span className="text-slate-400">Exchange</span>
              <select
                value={exchange}
                onChange={(e) => setExchange(e.target.value as "NSE" | "BSE")}
                className="w-full rounded border border-slate-700 bg-terminal-card px-2 py-1.5 text-white"
              >
                <option value="NSE">NSE</option>
                <option value="BSE">BSE</option>
              </select>
            </label>
            <label className="space-y-1">
              <span className="text-slate-400">Capital (₹)</span>
              <input
                type="number"
                value={capital}
                onChange={(e) => setCapital(Number(e.target.value) || 0)}
                className="w-full rounded border border-slate-700 bg-terminal-card px-2 py-1.5 font-mono text-white"
              />
            </label>
            <label className="space-y-1">
              <span className="text-slate-400">Risk %</span>
              <input
                type="number"
                step={0.1}
                value={riskPct}
                onChange={(e) => setRiskPct(Number(e.target.value) || 0)}
                className="w-full rounded border border-slate-700 bg-terminal-card px-2 py-1.5 font-mono text-white"
              />
            </label>
            <label className="space-y-1">
              <span className="text-slate-400">Entry Price</span>
              <input
                type="number"
                step={0.05}
                value={entryPrice}
                onChange={(e) => setEntryPrice(Number(e.target.value) || 0)}
                className="w-full rounded border border-slate-700 bg-terminal-card px-2 py-1.5 font-mono text-white"
              />
            </label>
            <label className="space-y-1">
              <span className="text-slate-400">Stop Loss</span>
              <input
                type="number"
                step={0.05}
                value={stopLoss}
                onChange={(e) => setStopLoss(Number(e.target.value) || 0)}
                className="w-full rounded border border-slate-700 bg-terminal-card px-2 py-1.5 font-mono text-white"
              />
            </label>
            <label className="space-y-1">
              <span className="text-slate-400">Target</span>
              <input
                type="number"
                step={0.05}
                value={target}
                onChange={(e) => setTarget(Number(e.target.value) || 0)}
                className="w-full rounded border border-slate-700 bg-terminal-card px-2 py-1.5 font-mono text-white"
              />
            </label>
            <label className="space-y-1">
              <span className="text-slate-400">Qty (Auto if blank)</span>
              <input
                type="number"
                placeholder="Auto"
                value={manualQty}
                onChange={(e) => setManualQty(e.target.value)}
                className="w-full rounded border border-slate-700 bg-terminal-card px-2 py-1.5 font-mono text-white"
              />
            </label>
          </div>

          {calcError && (
            <div className="rounded border border-rose-500/30 bg-rose-500/10 p-2.5 text-xs text-rose-300">
              {calcError}
            </div>
          )}

          {result && (
            <div className="space-y-3">
              {result.warnings.length > 0 && (
                <div className="flex items-start gap-2 rounded border border-amber-500/30 bg-amber-500/10 p-2.5 text-xs text-amber-200">
                  <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-amber-400" />
                  <div>{result.warnings.join(" ")}</div>
                </div>
              )}

              <div className="grid grid-cols-2 gap-3 sm:grid-cols-4 text-xs">
                {[
                  ["Max Risk Budget", `₹${result.max_risk_amount.toLocaleString("en-IN")}`],
                  ["Position Size", `${result.effective_quantity} qty (Rec: ${result.recommended_quantity})`],
                  ["Gross R:R / Net R:R", `1:${result.risk_reward_gross} / 1:${result.risk_reward_net}`],
                  ["Breakeven Move", `${result.breakeven_points.toFixed(2)} pts`],
                  ["Gross Loss / Net Loss", `₹${result.gross_potential_loss} / ₹${result.net_potential_loss}`],
                  ["Gross Profit / Net Profit", `₹${result.gross_potential_profit} / ₹${result.net_potential_profit}`],
                  ["Brokerage (Roundtrip)", `₹${result.charges_at_target.brokerage.toFixed(2)}`],
                  ["Total Charges (Target)", `₹${result.charges_at_target.total_charges.toFixed(2)}`],
                ].map(([label, val]) => (
                  <div key={label} className="rounded border border-slate-800 bg-terminal-card p-2.5">
                    <div className="text-[10px] text-slate-500">{label}</div>
                    <div className="mt-0.5 font-mono font-bold text-white">{val}</div>
                  </div>
                ))}
              </div>

              <div className="rounded border border-slate-800 bg-slate-900/50 p-3 text-[11px] text-slate-300 font-mono">
                Charges Itemization @ Target ({result.exchange}): Brokerage ₹{result.charges_at_target.brokerage} ·
                STT ₹{result.charges_at_target.stt} · Exch Txn ₹{result.charges_at_target.exchange_txn} · SEBI ₹
                {result.charges_at_target.sebi_fee} · Stamp ₹{result.charges_at_target.stamp_duty} · IPFT ₹
                {result.charges_at_target.ipft} · GST ₹{result.charges_at_target.gst}
              </div>
            </div>
          )}
        </section>

        {/* Configurable Risk Limits & NSE/BSE Charge Schedule */}
        <section className="lg:col-span-5 rounded-lg border border-terminal-border bg-terminal-card p-4 space-y-4">
          <div className="flex items-center justify-between border-b border-slate-800 pb-2.5">
            <h3 className="text-xs font-bold uppercase tracking-wider text-white">
              Risk Limits & Charge Schedule
            </h3>
            <button
              onClick={() => void handleSaveSettings()}
              className="inline-flex items-center gap-1 rounded bg-emerald-600 px-3 py-1 text-xs font-semibold text-white hover:bg-emerald-500"
            >
              <Save className="h-3.5 w-3.5" /> Save
            </button>
          </div>

          {savedNotice && <div className="text-xs text-emerald-400">{savedNotice}</div>}

          {limits && (
            <div className="space-y-2">
              <div className="text-[10px] font-bold uppercase text-slate-400">Daily & Per-Trade Limits</div>
              <div className="grid grid-cols-2 gap-2 text-xs">
                <label className="space-y-0.5">
                  <span className="text-[11px] text-slate-500">Max Risk / Trade (%)</span>
                  <input
                    type="number"
                    step={0.1}
                    value={limits.max_risk_per_trade_pct}
                    onChange={(e) =>
                      setLimits({ ...limits, max_risk_per_trade_pct: Number(e.target.value) || 0.5 })
                    }
                    className="w-full rounded border border-slate-700 bg-slate-900 px-2 py-1 font-mono text-white"
                  />
                </label>
                <label className="space-y-0.5">
                  <span className="text-[11px] text-slate-500">Max Daily Loss (%)</span>
                  <input
                    type="number"
                    step={0.5}
                    value={limits.max_daily_loss_pct}
                    onChange={(e) => setLimits({ ...limits, max_daily_loss_pct: Number(e.target.value) || 1.0 })}
                    className="w-full rounded border border-slate-700 bg-slate-900 px-2 py-1 font-mono text-white"
                  />
                </label>
                <label className="space-y-0.5">
                  <span className="text-[11px] text-slate-500">Max Open Positions</span>
                  <input
                    type="number"
                    value={limits.max_open_positions}
                    onChange={(e) => setLimits({ ...limits, max_open_positions: Number(e.target.value) || 1 })}
                    className="w-full rounded border border-slate-700 bg-slate-900 px-2 py-1 font-mono text-white"
                  />
                </label>
                <label className="space-y-0.5">
                  <span className="text-[11px] text-slate-500">Paper Slippage (bps)</span>
                  <input
                    type="number"
                    step={0.5}
                    value={limits.default_slippage_bps}
                    onChange={(e) => setLimits({ ...limits, default_slippage_bps: Number(e.target.value) || 0 })}
                    className="w-full rounded border border-slate-700 bg-slate-900 px-2 py-1 font-mono text-white"
                  />
                </label>
              </div>
            </div>
          )}

          {schedule && (
            <div className="space-y-2 border-t border-slate-800 pt-3">
              <div className="text-[10px] font-bold uppercase text-slate-400">
                Configurable Statutory & Brokerage Rates
              </div>
              <div className="grid grid-cols-2 gap-2 text-xs">
                <label className="space-y-0.5">
                  <span className="text-[11px] text-slate-500">Brokerage Rate (dec)</span>
                  <input
                    type="number"
                    step={0.0001}
                    value={schedule.brokerage_pct}
                    onChange={(e) => setSchedule({ ...schedule, brokerage_pct: Number(e.target.value) || 0 })}
                    className="w-full rounded border border-slate-700 bg-slate-900 px-2 py-1 font-mono text-white"
                  />
                </label>
                <label className="space-y-0.5">
                  <span className="text-[11px] text-slate-500">Max Brokerage / Order (₹)</span>
                  <input
                    type="number"
                    value={schedule.max_brokerage_per_order}
                    onChange={(e) =>
                      setSchedule({ ...schedule, max_brokerage_per_order: Number(e.target.value) || 0 })
                    }
                    className="w-full rounded border border-slate-700 bg-slate-900 px-2 py-1 font-mono text-white"
                  />
                </label>
                <label className="space-y-0.5">
                  <span className="text-[11px] text-slate-500">STT Sell Rate (dec)</span>
                  <input
                    type="number"
                    step={0.00005}
                    value={schedule.stt_sell_pct}
                    onChange={(e) => setSchedule({ ...schedule, stt_sell_pct: Number(e.target.value) || 0 })}
                    className="w-full rounded border border-slate-700 bg-slate-900 px-2 py-1 font-mono text-white"
                  />
                </label>
                <label className="space-y-0.5">
                  <span className="text-[11px] text-slate-500">GST Rate (dec)</span>
                  <input
                    type="number"
                    step={0.01}
                    value={schedule.gst_pct}
                    onChange={(e) => setSchedule({ ...schedule, gst_pct: Number(e.target.value) || 0 })}
                    className="w-full rounded border border-slate-700 bg-slate-900 px-2 py-1 font-mono text-white"
                  />
                </label>
              </div>
            </div>
          )}
        </section>
      </div>
    </div>
  );
};
