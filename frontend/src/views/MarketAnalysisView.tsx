import React, { useCallback, useEffect, useState } from "react";
import { AlertTriangle, CheckCircle2, Info, RotateCcw, Save, ShieldAlert } from "lucide-react";
import { DataStatusBadge } from "../components/StatusBadges";
import { formatNum } from "../components/QuoteCard";
import { apiClient } from "../services/api";
import type {
  DirectionEngineConfig,
  DirectionFactorConfig,
  MarketBiasLabel,
  MarketDirectionReport,
  PreMarketBriefing,
} from "../types/market";

export const BiasBadge: React.FC<{ bias: MarketBiasLabel }> = ({ bias }) => {
  const styles: Record<MarketBiasLabel, string> = {
    "STRONG BULLISH": "bg-emerald-500/20 text-emerald-300 border-emerald-500/40",
    BULLISH: "bg-emerald-500/10 text-emerald-400 border-emerald-500/30",
    NEUTRAL: "bg-slate-700/40 text-slate-200 border-slate-600/40",
    BEARISH: "bg-rose-500/10 text-rose-400 border-rose-500/30",
    "STRONG BEARISH": "bg-rose-500/20 text-rose-300 border-rose-500/40",
    "INSUFFICIENT DATA": "bg-amber-500/15 text-amber-300 border-amber-500/30",
  };
  return (
    <span className={`inline-flex items-center rounded border px-2.5 py-1 text-xs font-bold ${styles[bias]}`}>
      {bias}
    </span>
  );
};

interface MarketAnalysisViewProps {
  report: MarketDirectionReport | null;
  onReportUpdated: (report: MarketDirectionReport) => void;
}

export const MarketAnalysisView: React.FC<MarketAnalysisViewProps> = ({ report, onReportUpdated }) => {
  const [config, setConfig] = useState<DirectionEngineConfig | null>(null);
  const [preMarket, setPreMarket] = useState<PreMarketBriefing | null>(null);
  const [saving, setSaving] = useState(false);
  const [saveMessage, setSaveMessage] = useState<string | null>(null);

  const loadData = useCallback(async () => {
    const [cfg, pre, ev] = await Promise.all([
      apiClient.getDirectionConfig(),
      apiClient.getPreMarket(),
      apiClient.evaluateDirection(),
    ]);
    setConfig(cfg);
    setPreMarket(pre);
    onReportUpdated(ev);
  }, [onReportUpdated]);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  const updateFactor = (factorId: DirectionFactorConfig["factor_id"], patch: Partial<DirectionFactorConfig>) => {
    setConfig((prev) =>
      prev
        ? {
            ...prev,
            factors: prev.factors.map((f) => (f.factor_id === factorId ? { ...f, ...patch } : f)),
          }
        : prev
    );
    setSaveMessage(null);
  };

  const handleSave = async () => {
    if (!config) return;
    setSaving(true);
    try {
      const saved = await apiClient.updateDirectionConfig(config.factors, config.min_active_weight_pct);
      setConfig(saved);
      const ev = await apiClient.evaluateDirection();
      onReportUpdated(ev);
      setSaveMessage("Weights & ON/OFF switches saved and recalculated.");
    } finally {
      setSaving(false);
    }
  };

  const handleReset = async () => {
    setSaving(true);
    try {
      const reset = await apiClient.resetDirectionConfig();
      setConfig(reset);
      const ev = await apiClient.evaluateDirection();
      onReportUpdated(ev);
      setSaveMessage("Restored default weights.");
    } finally {
      setSaving(false);
    }
  };

  const scorePct = report?.score ?? 0;

  return (
    <div className="space-y-6">
      {/* Top Confirmation Score Header */}
      <section className="rounded-lg border border-terminal-border bg-terminal-panel p-5">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div className="max-w-2xl">
            <h2 className="text-base font-bold text-white">Market Direction Confirmation Engine (0–100)</h2>
            <p className="mt-1 text-xs text-slate-400">{report?.calculation_explanation ?? "Evaluating..."}</p>
          </div>
          <div className="flex items-center gap-3">
            {report && <BiasBadge bias={report.bias} />}
            <div className="rounded-lg border border-slate-800 bg-terminal-card px-4 py-2 text-right">
              <div className="text-[10px] uppercase text-slate-500">Confirmation Score</div>
              <div className="font-mono text-2xl font-bold tabular-nums text-white">
                {report?.score !== null && report?.score !== undefined ? `${report.score.toFixed(1)}` : "—"}
                <span className="text-xs font-normal text-slate-500"> / 100</span>
              </div>
            </div>
          </div>
        </div>

        {/* Visual 0-100 Gauge */}
        <div className="mt-4">
          <div className="h-2.5 w-full overflow-hidden rounded-full bg-slate-800">
            <div
              className={`h-full transition-all duration-300 ${
                scorePct >= 60 ? "bg-emerald-500" : scorePct <= 40 && report?.score !== null ? "bg-rose-500" : "bg-amber-400"
              }`}
              style={{ width: `${report?.score !== null && report?.score !== undefined ? scorePct : 0}%` }}
            />
          </div>
          <div className="mt-1.5 flex justify-between text-[10px] text-slate-500 font-mono">
            <span>0 STRONG BEARISH</span>
            <span>25 BEARISH</span>
            <span>50 NEUTRAL</span>
            <span>75 STRONG BULLISH</span>
            <span>100</span>
          </div>
        </div>

        {/* Non-probability & separation disclaimer */}
        {report && (
          <div className="mt-4 flex items-start gap-2 rounded border border-sky-500/25 bg-sky-500/10 p-3 text-xs text-sky-200">
            <Info className="mt-0.5 h-4 w-4 shrink-0 text-sky-400" />
            <div>{report.disclaimer}</div>
          </div>
        )}
      </section>

      {/* Conflicts, Delayed, and Missing Data Warnings */}
      {report &&
        (report.conflicting_signals.length > 0 ||
          report.delayed_data_warnings.length > 0 ||
          report.missing_data_warnings.length > 0) && (
          <section className="grid grid-cols-1 gap-4 lg:grid-cols-3">
            <div className="rounded-lg border border-amber-500/30 bg-amber-500/10 p-3.5">
              <div className="flex items-center gap-1.5 text-xs font-bold text-amber-300">
                <ShieldAlert className="h-4 w-4" /> Conflicting Signals
              </div>
              {report.conflicting_signals.length === 0 ? (
                <p className="mt-2 text-xs text-slate-400">No conflicting directional signals detected.</p>
              ) : (
                <ul className="mt-2 space-y-1 text-xs text-amber-100">
                  {report.conflicting_signals.map((c) => (
                    <li key={c}>{c}</li>
                  ))}
                </ul>
              )}
            </div>

            <div className="rounded-lg border border-orange-500/30 bg-orange-500/10 p-3.5">
              <div className="flex items-center gap-1.5 text-xs font-bold text-orange-300">
                <AlertTriangle className="h-4 w-4" /> Delayed / Simulated Warnings
              </div>
              {report.delayed_data_warnings.length === 0 ? (
                <p className="mt-2 text-xs text-slate-400">No delayed or simulated factor inputs.</p>
              ) : (
                <ul className="mt-2 space-y-1 text-xs text-orange-100">
                  {report.delayed_data_warnings.map((w) => (
                    <li key={w}>{w}</li>
                  ))}
                </ul>
              )}
            </div>

            <div className="rounded-lg border border-rose-500/30 bg-rose-500/10 p-3.5">
              <div className="flex items-center gap-1.5 text-xs font-bold text-rose-300">
                <AlertTriangle className="h-4 w-4" /> Missing Data Warnings ({report.missing_data_warnings.length})
              </div>
              {report.missing_data_warnings.length === 0 ? (
                <p className="mt-2 text-xs text-slate-400">All enabled factors supplied valid data.</p>
              ) : (
                <ul className="mt-2 max-h-28 space-y-1 overflow-y-auto text-[11px] text-rose-200">
                  {report.missing_data_warnings.map((w) => (
                    <li key={w}>• {w}</li>
                  ))}
                </ul>
              )}
            </div>
          </section>
        )}

      {/* Configurable 9-Factor Sequence Table */}
      <section className="rounded-lg border border-terminal-border bg-terminal-card p-4">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-terminal-border pb-3">
          <div>
            <h3 className="text-sm font-bold text-white">9-Step Confirmation Sequence & Weight Controls</h3>
            <p className="text-xs text-slate-400">
              Disabled indicators automatically re-normalize active weights to 100%.
            </p>
          </div>
          <div className="flex items-center gap-2">
            {saveMessage && (
              <span className="inline-flex items-center gap-1 text-xs text-emerald-400">
                <CheckCircle2 className="h-3.5 w-3.5" /> {saveMessage}
              </span>
            )}
            <button
              onClick={handleReset}
              disabled={saving}
              className="inline-flex items-center gap-1.5 rounded border border-slate-700 bg-slate-800 px-3 py-1.5 text-xs font-medium text-slate-200 hover:bg-slate-700 disabled:opacity-50"
            >
              <RotateCcw className="h-3.5 w-3.5" /> Reset
            </button>
            <button
              onClick={handleSave}
              disabled={saving || !config}
              className="inline-flex items-center gap-1.5 rounded bg-emerald-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-emerald-500 disabled:opacity-50"
            >
              <Save className="h-3.5 w-3.5" /> Save & Recalculate
            </button>
          </div>
        </div>

        <div className="mt-3 overflow-x-auto">
          <table className="w-full min-w-[780px] text-left text-xs">
            <thead>
              <tr className="border-b border-slate-800 text-[11px] uppercase text-slate-400">
                <th className="py-2 pr-3">#</th>
                <th className="py-2 pr-3">Factor</th>
                <th className="py-2 pr-3">ON/OFF</th>
                <th className="py-2 pr-3">Weight</th>
                <th className="py-2 pr-3">Norm %</th>
                <th className="py-2 pr-3">Eff %</th>
                <th className="py-2 pr-3">Contrib</th>
                <th className="py-2 pr-3">Status</th>
                <th className="py-2">Basis / Reason</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/70">
              {config?.factors.map((fcfg) => {
                const evalRow = report?.factors.find((r) => r.factor_id === fcfg.factor_id);
                return (
                  <tr key={fcfg.factor_id} className="hover:bg-slate-900/40">
                    <td className="py-2.5 pr-3 font-mono text-slate-500">{fcfg.order}</td>
                    <td className="py-2.5 pr-3">
                      <div className="font-semibold text-slate-200">{fcfg.label}</div>
                      <div className="text-[10px] text-slate-500">{fcfg.description}</div>
                    </td>
                    <td className="py-2.5 pr-3">
                      <button
                        onClick={() => updateFactor(fcfg.factor_id, { enabled: !fcfg.enabled })}
                        className={`rounded border px-2 py-0.5 text-[10px] font-semibold ${
                          fcfg.enabled
                            ? "border-emerald-500/40 bg-emerald-500/15 text-emerald-300"
                            : "border-slate-700 bg-slate-800 text-slate-400"
                        }`}
                      >
                        {fcfg.enabled ? "ON" : "OFF"}
                      </button>
                    </td>
                    <td className="py-2.5 pr-3">
                      <input
                        type="number"
                        min={0}
                        max={100}
                        step={1}
                        value={fcfg.weight}
                        onChange={(e) =>
                          updateFactor(fcfg.factor_id, {
                            weight: Math.max(0, Math.min(100, Number(e.target.value) || 0)),
                          })
                        }
                        className="w-16 rounded border border-slate-700 bg-slate-900 px-2 py-1 font-mono text-xs text-white"
                      />
                    </td>
                    <td className="py-2.5 pr-3 font-mono tabular-nums text-slate-300">
                      {evalRow ? `${evalRow.normalized_weight_pct.toFixed(1)}%` : "—"}
                    </td>
                    <td className="py-2.5 pr-3 font-mono tabular-nums text-slate-300">
                      {evalRow ? `${evalRow.effective_weight_pct.toFixed(1)}%` : "—"}
                    </td>
                    <td className="py-2.5 pr-3 font-mono font-semibold tabular-nums text-white">
                      {evalRow ? evalRow.weighted_contribution.toFixed(2) : "—"}
                    </td>
                    <td className="py-2.5 pr-3">
                      {evalRow && <DataStatusBadge status={evalRow.data_status} />}
                    </td>
                    <td className="py-2.5 text-[11px] text-slate-400">{evalRow?.reason ?? "—"}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </section>

      {/* Pre-Market Opening Briefing (Section 15) */}
      {preMarket && (
        <section className="rounded-lg border border-terminal-border bg-terminal-panel p-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h3 className="text-sm font-bold text-white">Pre-Market Opening Assessment (Separate from Intraday Bias)</h3>
              <p className="mt-0.5 text-xs text-slate-400">{preMarket.separation_note}</p>
            </div>
            <BiasBadge bias={preMarket.expected_bias} />
          </div>
          <div className="mt-4 grid grid-cols-2 gap-3 sm:grid-cols-5 text-xs">
            <div className="rounded border border-slate-800 bg-terminal-card p-2.5">
              <div className="text-[10px] text-slate-500">Expected Opening</div>
              <div className="mt-0.5 font-semibold text-sky-300">
                {preMarket.expected_opening.replace(/_/g, " ")}
              </div>
            </div>
            <div className="rounded border border-slate-800 bg-terminal-card p-2.5">
              <div className="text-[10px] text-slate-500">GIFT NIFTY Gap</div>
              <div className="mt-0.5 font-mono text-white">
                {preMarket.gift_nifty_gap_points !== null ? `${preMarket.gift_nifty_gap_points} pts` : "—"}
              </div>
            </div>
            <div className="rounded border border-slate-800 bg-terminal-card p-2.5">
              <div className="text-[10px] text-slate-500">NIFTY Prev Close</div>
              <div className="mt-0.5 font-mono text-white">{formatNum(preMarket.nifty_previous_close)}</div>
            </div>
            <div className="rounded border border-slate-800 bg-terminal-card p-2.5">
              <div className="text-[10px] text-slate-500">SENSEX Prev Close</div>
              <div className="mt-0.5 font-mono text-white">{formatNum(preMarket.sensex_previous_close)}</div>
            </div>
            <div className="rounded border border-slate-800 bg-terminal-card p-2.5">
              <div className="text-[10px] text-slate-500">India VIX</div>
              <div className="mt-0.5 font-mono text-white">{formatNum(preMarket.india_vix_value)}</div>
            </div>
          </div>
        </section>
      )}
    </div>
  );
};
