import React, { useCallback, useEffect, useState } from "react";
import { Upload } from "lucide-react";
import { ChartControlPanel } from "../components/ChartControlPanel";
import { CombinedAnalysisPanel } from "../components/CombinedAnalysisPanel";
import { DataStatusBadge, SessionBadge } from "../components/StatusBadges";
import { TradingChart } from "../components/TradingChart";
import { apiClient } from "../services/api";
import type {
  ChartAnalysisResponse,
  ChartPreferences,
  InstrumentMetadata,
  NormalizedCandle,
  Timeframe,
} from "../types/market";

const DEFAULT_PREFS: ChartPreferences = {
  show_ema_fast: true,
  show_ema_mid: true,
  show_ema_trend: true,
  show_rsi: true,
  show_volume: true,
  show_bos: true,
  show_choch: true,
  show_order_blocks: true,
  show_fvg: true,
  show_liquidity_sweep: true,
  show_bsl: true,
  show_ssl: true,
  show_equal_highs: true,
  show_equal_lows: true,
  show_premium_discount: true,
  show_support: true,
  show_resistance: true,
  show_pdh_pdl: true,
  ema_fast_color: "#38bdf8",
  ema_mid_color: "#f59e0b",
  ema_trend_color: "#a855f7",
  params: {
    ema_fast_period: 9,
    ema_mid_period: 15,
    ema_trend_period: 200,
    rsi_period: 14,
    rsi_overbought: 70,
    rsi_oversold: 30,
  },
};

const TIMEFRAMES: Timeframe[] = ["1m", "3m", "5m", "15m", "30m", "1h", "1d"];

interface ChartsViewProps {
  symbol: string;
  onSymbolChange: (symbol: string) => void;
  demoModeActive: boolean;
  onToggleDemoMode: (enabled: boolean) => Promise<void>;
}

export const ChartsView: React.FC<ChartsViewProps> = ({
  symbol,
  onSymbolChange,
  demoModeActive,
  onToggleDemoMode,
}) => {
  const [timeframe, setTimeframe] = useState<Timeframe>("5m");
  const [instruments, setInstruments] = useState<InstrumentMetadata[]>([]);
  const [prefs, setPrefs] = useState<ChartPreferences>(() => {
    try {
      const saved = localStorage.getItem("intraday_chart_prefs");
      return saved ? (JSON.parse(saved) as ChartPreferences) : DEFAULT_PREFS;
    } catch {
      return DEFAULT_PREFS;
    }
  });
  const [analysis, setAnalysis] = useState<ChartAnalysisResponse | null>(null);
  const [chartError, setChartError] = useState<string | null>(null);
  const [importedCandles, setImportedCandles] = useState<NormalizedCandle[] | null>(null);
  const [importError, setImportError] = useState<string | null>(null);

  useEffect(() => {
    void apiClient.getInstruments().then(setInstruments).catch(() => {});
    void apiClient
      .getChartPreferences()
      .then((serverPrefs) => {
        setPrefs(serverPrefs);
        localStorage.setItem("intraday_chart_prefs", JSON.stringify(serverPrefs));
      })
      .catch(() => {});
  }, []);

  const loadChart = useCallback(async () => {
    setChartError(null);
    try {
      if (importedCandles) {
        const res = await apiClient.computeChartFromCandles({
          symbol,
          exchange: instruments.find((i) => i.symbol === symbol)?.exchange ?? "NSE",
          timeframe,
          candles: importedCandles,
          is_simulated: true,
          params: prefs.params,
        });
        setAnalysis(res);
        return;
      }
      const res = await apiClient.getChartAnalysis(symbol, timeframe, prefs.params);
      setAnalysis(res);
    } catch (err) {
      setChartError(err instanceof Error ? err.message : "Failed to load chart data");
    }
  }, [symbol, timeframe, prefs.params, importedCandles, instruments, demoModeActive]);

  useEffect(() => {
    void loadChart();
  }, [loadChart]);

  const handlePrefsChange = (next: ChartPreferences) => {
    setPrefs(next);
    localStorage.setItem("intraday_chart_prefs", JSON.stringify(next));
    void apiClient.saveChartPreferences(next).catch(() => {});
  };

  const handleFileUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setImportError(null);
    try {
      const text = await file.text();
      let parsed: NormalizedCandle[] = [];
      if (file.name.toLowerCase().endsWith(".json")) {
        const raw = JSON.parse(text);
        const arr = Array.isArray(raw) ? raw : raw.candles ?? [];
        parsed = arr.map((r: Record<string, unknown>) => ({
          timestamp: Number(r.timestamp ?? r.time),
          open: Number(r.open),
          high: Number(r.high),
          low: Number(r.low),
          close: Number(r.close),
          volume: Number(r.volume ?? 0),
          is_closed: true,
        }));
      } else {
        // CSV: timestamp,open,high,low,close,volume
        const lines = text.trim().split(/\r?\n/);
        for (const line of lines.slice(1)) {
          const [ts, o, h, l, c, v] = line.split(",").map((s) => s.trim());
          if (!ts || !o) continue;
          const epoch = /^\d+$/.test(ts) ? Number(ts) : Math.floor(Date.parse(ts) / 1000);
          parsed.push({
            timestamp: epoch,
            open: Number(o),
            high: Number(h),
            low: Number(l),
            close: Number(c),
            volume: Number(v ?? 0),
            is_closed: true,
          });
        }
      }
      if (parsed.length === 0) {
        setImportError("No valid OHLCV rows found in file.");
        return;
      }
      setImportedCandles(parsed);
    } catch (err) {
      setImportError(err instanceof Error ? err.message : "Failed to parse OHLCV file");
    }
  };

  const symbolOptions = instruments;

  return (
    <div className="space-y-4">
      {!demoModeActive && analysis && analysis.candles.length === 0 && (
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-amber-500/30 bg-amber-500/10 p-3 text-xs text-amber-200">
          <span>
            No authorized candle feed configured for <strong>{symbol}</strong>. Configure your broker/API key in{" "}
            <code className="rounded bg-black/30 px-1">.env</code>, import an OHLCV CSV/JSON file, or enable DEMO DATA
            preview to test the chart engine.
          </span>
          <button
            onClick={() => void onToggleDemoMode(true)}
            className="rounded border border-purple-400/40 bg-purple-500/20 px-3 py-1.5 text-xs font-semibold text-purple-200 hover:bg-purple-500/30"
          >
            Enable DEMO DATA Preview
          </button>
        </div>
      )}

      {chartError && (
        <div className="rounded border border-rose-500/30 bg-rose-500/10 p-2.5 text-xs text-rose-300">
          {chartError}
        </div>
      )}
      {/* Chart Toolbar */}
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-terminal-border bg-terminal-panel p-3">
        <div className="flex flex-wrap items-center gap-2.5">
          <select
            value={symbol}
            onChange={(e) => {
              setImportedCandles(null);
              onSymbolChange(e.target.value);
            }}
            className="rounded border border-slate-700 bg-terminal-card px-2.5 py-1.5 text-xs font-semibold text-white"
          >
            {symbolOptions.length === 0 ? (
              <option value={symbol}>{symbol}</option>
            ) : (
              symbolOptions.map((item) => (
                <option key={item.symbol} value={item.symbol}>
                  {item.symbol} ({item.exchange})
                </option>
              ))
            )}
          </select>

          <div className="flex items-center rounded border border-slate-800 bg-terminal-card p-0.5">
            {TIMEFRAMES.map((tf) => (
              <button
                key={tf}
                onClick={() => setTimeframe(tf)}
                className={`rounded px-2 py-1 text-xs font-semibold ${
                  timeframe === tf ? "bg-emerald-600 text-white" : "text-slate-400 hover:text-white"
                }`}
              >
                {tf}
              </button>
            ))}
          </div>

          {analysis && (
            <>
              <DataStatusBadge status={analysis.status} />
              <SessionBadge session={analysis.session_status} />
            </>
          )}
        </div>

        <div className="flex items-center gap-2">
          {importedCandles && (
            <button
              onClick={() => setImportedCandles(null)}
              className="rounded border border-amber-500/40 bg-amber-500/15 px-2.5 py-1 text-xs text-amber-200 hover:bg-amber-500/25"
            >
              Clear Imported Dataset
            </button>
          )}
          <label className="inline-flex cursor-pointer items-center gap-1.5 rounded border border-terminal-border bg-terminal-card px-2.5 py-1.5 text-xs text-slate-200 hover:bg-slate-800">
            <Upload className="h-3.5 w-3.5" />
            Import OHLCV (CSV/JSON)
            <input type="file" accept=".csv,.json" onChange={handleFileUpload} className="hidden" />
          </label>
        </div>
      </div>

      {importError && (
        <div className="rounded border border-rose-500/30 bg-rose-500/10 p-2.5 text-xs text-rose-300">
          {importError}
        </div>
      )}

      {analysis && analysis.validation_warnings.length > 0 && (
        <div className="rounded border border-amber-500/30 bg-amber-500/10 p-2.5 text-xs text-amber-200">
          {analysis.validation_warnings.join(" ")}
        </div>
      )}

      {/* Main Chart + Side Control Panel */}
      <div className="grid grid-cols-1 gap-4 xl:grid-cols-12">
        <div className="xl:col-span-9 space-y-4">
          <TradingChart analysis={analysis} preferences={prefs} />

          {/* Technical Indicator & Support/Resistance Summary Strip */}
          {analysis?.indicators && (
            <div className="grid grid-cols-1 gap-3 md:grid-cols-4 text-xs">
              <div className="rounded-lg border border-terminal-border bg-terminal-card p-3">
                <div className="text-[10px] uppercase text-slate-500">EMA Trend</div>
                <div className="mt-1 font-bold text-white">{analysis.indicators.ema_summary.ema_trend_label}</div>
                <div className="mt-1 text-[11px] text-slate-400">
                  Short: {analysis.indicators.ema_summary.short_term_momentum} · Trend:{" "}
                  {analysis.indicators.ema_summary.long_term_trend}
                </div>
              </div>
              <div className="rounded-lg border border-terminal-border bg-terminal-card p-3">
                <div className="text-[10px] uppercase text-slate-500">RSI ({analysis.indicators.rsi_summary.period})</div>
                <div className="mt-1 font-mono font-bold text-white">
                  {analysis.indicators.rsi_summary.current?.toFixed(2) ?? "—"} (
                  {analysis.indicators.rsi_summary.zone})
                </div>
                <div className="mt-1 text-[11px] text-slate-400">
                  Divergences: {analysis.indicators.rsi_summary.divergences.length}
                </div>
              </div>
              <div className="rounded-lg border border-terminal-border bg-terminal-card p-3">
                <div className="text-[10px] uppercase text-slate-500">Volume Analysis</div>
                <div className="mt-1 font-bold text-white">
                  {analysis.indicators.volume_summary.strength} (RVOL{" "}
                  {analysis.indicators.volume_summary.relative_volume ?? "—"})
                </div>
                <div className="mt-1 text-[11px] text-slate-400">
                  {analysis.indicators.volume_summary.breakout_status.replace(/_/g, " ")}
                </div>
              </div>
              <div className="rounded-lg border border-terminal-border bg-terminal-card p-3">
                <div className="text-[10px] uppercase text-slate-500">Nearest S/R & Pivots</div>
                <div className="mt-1 font-mono text-emerald-400">
                  Sup: {analysis.support_resistance?.nearest_support ?? "—"}
                </div>
                <div className="font-mono text-rose-400">
                  Res: {analysis.support_resistance?.nearest_resistance ?? "—"}
                </div>
              </div>
            </div>
          )}

          {/* Phase 7 Liquidity Alerts & Sweep Log */}
          {analysis?.liquidity && (
            <div className="rounded-lg border border-terminal-border bg-terminal-card p-3.5 text-xs">
              <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-800 pb-2">
                <span className="font-bold uppercase tracking-wider text-white">
                  Liquidity Pools & Sweep Alerts ({analysis.liquidity.sweeps.length} events)
                </span>
                <span className="font-mono text-[11px] text-slate-400">
                  BSL: {analysis.liquidity.nearest_bsl?.price.toFixed(2) ?? "—"} · SSL:{" "}
                  {analysis.liquidity.nearest_ssl?.price.toFixed(2) ?? "—"}
                </span>
              </div>
              {analysis.liquidity.alerts.length === 0 ? (
                <p className="mt-2 text-slate-400">No active BSL/SSL sweep or EQH/EQL targeted alerts on loaded bars.</p>
              ) : (
                <div className="mt-2 space-y-1.5">
                  {analysis.liquidity.alerts.slice(0, 6).map((al) => (
                    <div
                      key={al.alert_id}
                      className="flex flex-wrap items-center justify-between gap-2 rounded bg-slate-900/70 px-2.5 py-1.5"
                    >
                      <span className="text-slate-200">{al.message}</span>
                      <span
                        className={`rounded px-1.5 py-0.5 text-[10px] font-semibold ${
                          al.direction === "BULLISH"
                            ? "bg-emerald-500/15 text-emerald-300"
                            : al.direction === "BEARISH"
                              ? "bg-rose-500/15 text-rose-300"
                              : "bg-amber-500/15 text-amber-300"
                        }`}
                      >
                        {al.confirmation_status}
                      </span>
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}
        </div>

        <div className="xl:col-span-3 space-y-4">
          <CombinedAnalysisPanel summary={analysis?.combined_analysis ?? null} />
          <ChartControlPanel preferences={prefs} onChange={handlePrefsChange} />
        </div>
      </div>
    </div>
  );
};
