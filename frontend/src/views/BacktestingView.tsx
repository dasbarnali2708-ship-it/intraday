import React, { useEffect, useRef, useState } from "react";
import { ColorType, createChart, type IChartApi, type ISeriesApi, type UTCTimestamp } from "lightweight-charts";
import { FlaskConical, Play, Upload } from "lucide-react";
import { apiClient } from "../services/api";
import type { BacktestResponse, BacktestStrategyId, NormalizedCandle, Timeframe } from "../types/market";
import { formatChartTickIst, formatCrosshairIst } from "../utils/time";

const STRATEGIES: { id: BacktestStrategyId; label: string }[] = [
  { id: "EMA_CROSSOVER", label: "EMA 9/15 Crossover" },
  { id: "RSI_REVERSAL", label: "RSI (14) Overbought/Oversold" },
  { id: "VOLUME_BREAKOUT", label: "Volume Breakout" },
  { id: "BOS_FOLLOW", label: "Break of Structure (BOS)" },
  { id: "CHOCH_REVERSAL", label: "Change of Character (CHoCH)" },
  { id: "LIQUIDITY_SWEEP", label: "Liquidity Sweep (BSL/SSL)" },
  { id: "OB_REACTION", label: "Order Block Reaction" },
  { id: "FVG_REACTION", label: "Fair Value Gap Reaction" },
  { id: "SR_BREAKOUT", label: "Support/Resistance Breakout" },
];

export const BacktestingView: React.FC = () => {
  const [symbol, setSymbol] = useState("NIFTY 50");
  const [exchange, setExchange] = useState<"NSE" | "BSE">("NSE");
  const [timeframe, setTimeframe] = useState<Timeframe>("5m");
  const [strategy, setStrategy] = useState<BacktestStrategyId>("EMA_CROSSOVER");
  const [useEma200, setUseEma200] = useState(false);
  const [capital, setCapital] = useState(100000);
  const [riskPct, setRiskPct] = useState(1.0);
  const [stopPct, setStopPct] = useState(0.5);
  const [rr, setRr] = useState(2.0);
  const [slippageBps, setSlippageBps] = useState(2.0);
  const [oosSplitPct, setOosSplitPct] = useState(30);
  const [candles, setCandles] = useState<NormalizedCandle[] | undefined>(undefined);
  const [result, setResult] = useState<BacktestResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [running, setRunning] = useState(false);

  const chartContainerRef = useRef<HTMLDivElement | null>(null);
  const chartRef = useRef<IChartApi | null>(null);
  const equitySeriesRef = useRef<ISeriesApi<"Area"> | null>(null);

  useEffect(() => {
    const el = chartContainerRef.current;
    if (!el) return;
    const chart = createChart(el, {
      layout: { background: { type: ColorType.Solid, color: "#0b101b" }, textColor: "#94a3b8" },
      localization: { timeFormatter: formatCrosshairIst },
      grid: { vertLines: { color: "#161f30" }, horzLines: { color: "#161f30" } },
      rightPriceScale: { borderColor: "#1e293b" },
      timeScale: { borderColor: "#1e293b", timeVisible: true, tickMarkFormatter: formatChartTickIst },
      width: el.clientWidth,
      height: 240,
    });
    const series = chart.addAreaSeries({
      lineColor: "#10b981",
      topColor: "rgba(16, 185, 129, 0.35)",
      bottomColor: "rgba(16, 185, 129, 0.02)",
      lineWidth: 2,
    });
    chartRef.current = chart;
    equitySeriesRef.current = series;

    const ro = new ResizeObserver(() => {
      if (chartContainerRef.current && chartRef.current) {
        chartRef.current.applyOptions({ width: chartContainerRef.current.clientWidth });
      }
    });
    ro.observe(el);
    return () => {
      ro.disconnect();
      chart.remove();
      chartRef.current = null;
      equitySeriesRef.current = null;
    };
  }, []);

  useEffect(() => {
    if (!result || !equitySeriesRef.current) return;
    equitySeriesRef.current.setData(
      result.equity_curve.map((pt) => ({
        time: pt.timestamp as UTCTimestamp,
        value: pt.equity,
      }))
    );
    chartRef.current?.timeScale().fitContent();
  }, [result]);

  const handleUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setError(null);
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
      setCandles(parsed);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to parse OHLCV dataset");
    }
  };

  const handleRun = async () => {
    setRunning(true);
    setError(null);
    try {
      const res = await apiClient.runBacktest({
        symbol,
        exchange,
        timeframe,
        strategy,
        use_ema_200_filter: useEma200,
        initial_capital: capital,
        risk_percent_per_trade: riskPct,
        stop_loss_pct: stopPct / 100.0,
        risk_reward_ratio: rr,
        slippage_bps: slippageBps,
        out_of_sample_split_pct: oosSplitPct / 100.0,
        candles,
      });
      setResult(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Backtest failed");
      setResult(null);
    } finally {
      setRunning(false);
    }
  };

  return (
    <div className="space-y-5">
      <section className="rounded-lg border border-terminal-border bg-terminal-panel p-4 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2">
            <FlaskConical className="h-5 w-5 text-emerald-400" />
            <div>
              <h2 className="text-sm font-bold text-white">Non-Look-Ahead Strategy Backtesting Engine</h2>
              <p className="text-xs text-slate-400">
                Causal bar-by-bar evaluation, next-bar-open fills, slippage, NSE/BSE brokerage &amp; out-of-sample split.
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2">
            <label className="inline-flex cursor-pointer items-center gap-1.5 rounded border border-terminal-border bg-terminal-card px-2.5 py-1.5 text-xs text-slate-200 hover:bg-slate-800">
              <Upload className="h-3.5 w-3.5" />
              {candles ? `${candles.length} Bars Loaded` : "Import Historical OHLCV"}
              <input type="file" accept=".csv,.json" onChange={handleUpload} className="hidden" />
            </label>
            <button
              onClick={() => void handleRun()}
              disabled={running}
              className="inline-flex items-center gap-1.5 rounded bg-emerald-600 px-3.5 py-1.5 text-xs font-semibold text-white hover:bg-emerald-500 disabled:opacity-50"
            >
              <Play className="h-3.5 w-3.5" />
              {running ? "Running..." : "Run Backtest"}
            </button>
          </div>
        </div>

        <div className="grid grid-cols-2 gap-3 sm:grid-cols-4 lg:grid-cols-6 text-xs">
          <label className="space-y-1">
            <span className="text-slate-400">Strategy</span>
            <select
              value={strategy}
              onChange={(e) => setStrategy(e.target.value as BacktestStrategyId)}
              className="w-full rounded border border-slate-700 bg-terminal-card px-2 py-1.5 text-white"
            >
              {STRATEGIES.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.label}
                </option>
              ))}
            </select>
          </label>
          <label className="space-y-1">
            <span className="text-slate-400">Symbol / Exch</span>
            <div className="flex gap-1">
              <input
                type="text"
                value={symbol}
                onChange={(e) => setSymbol(e.target.value.toUpperCase())}
                className="w-2/3 rounded border border-slate-700 bg-terminal-card px-2 py-1.5 text-white"
              />
              <select
                value={exchange}
                onChange={(e) => setExchange(e.target.value as "NSE" | "BSE")}
                className="w-1/3 rounded border border-slate-700 bg-terminal-card px-1 py-1.5 text-white"
              >
                <option value="NSE">NSE</option>
                <option value="BSE">BSE</option>
              </select>
            </div>
          </label>
          <label className="space-y-1">
            <span className="text-slate-400">Timeframe</span>
            <select
              value={timeframe}
              onChange={(e) => setTimeframe(e.target.value as Timeframe)}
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
            <span className="text-slate-400">Capital (₹)</span>
            <input
              type="number"
              value={capital}
              onChange={(e) => setCapital(Number(e.target.value) || 100000)}
              className="w-full rounded border border-slate-700 bg-terminal-card px-2 py-1.5 font-mono text-white"
            />
          </label>
          <label className="space-y-1">
            <span className="text-slate-400">SL % / R:R</span>
            <div className="flex gap-1">
              <input
                type="number"
                step={0.1}
                value={stopPct}
                onChange={(e) => setStopPct(Number(e.target.value) || 0.5)}
                className="w-1/2 rounded border border-slate-700 bg-terminal-card px-2 py-1.5 font-mono text-white"
              />
              <input
                type="number"
                step={0.25}
                value={rr}
                onChange={(e) => setRr(Number(e.target.value) || 2.0)}
                className="w-1/2 rounded border border-slate-700 bg-terminal-card px-2 py-1.5 font-mono text-white"
              />
            </div>
          </label>
          <label className="space-y-1">
            <span className="text-slate-400">Slip (bps) / OOS %</span>
            <div className="flex gap-1">
              <input
                type="number"
                step={0.5}
                value={slippageBps}
                onChange={(e) => setSlippageBps(Number(e.target.value) || 0)}
                className="w-1/2 rounded border border-slate-700 bg-terminal-card px-2 py-1.5 font-mono text-white"
              />
              <input
                type="number"
                step={5}
                min={0}
                max={50}
                value={oosSplitPct}
                onChange={(e) => setOosSplitPct(Number(e.target.value) || 0)}
                className="w-1/2 rounded border border-slate-700 bg-terminal-card px-2 py-1.5 font-mono text-white"
              />
            </div>
          </label>
        </div>

        <div className="flex flex-wrap items-center gap-4 text-xs">
          <label className="inline-flex items-center gap-2 text-slate-300 cursor-pointer">
            <input
              type="checkbox"
              checked={useEma200}
              onChange={(e) => setUseEma200(e.target.checked)}
              className="rounded border-slate-700 bg-slate-900"
            />
            Apply EMA 200 Trend Filter
          </label>
          <label className="inline-flex items-center gap-2 text-slate-300">
            <span>Risk % / Trade:</span>
            <input
              type="number"
              step={0.25}
              value={riskPct}
              onChange={(e) => setRiskPct(Number(e.target.value) || 1.0)}
              className="w-16 rounded border border-slate-700 bg-terminal-card px-2 py-0.5 font-mono text-white"
            />
          </label>
        </div>

        {error && (
          <div className="rounded border border-rose-500/30 bg-rose-500/10 p-2.5 text-xs text-rose-300">{error}</div>
        )}
      </section>

      {result && (
        <>
          <section className="grid grid-cols-2 gap-3 sm:grid-cols-5 text-xs">
            {[
              ["Total Trades", String(result.overall.total_trades)],
              ["Win Rate", `${result.overall.win_rate.toFixed(1)}%`],
              [
                "Profit Factor",
                result.overall.profit_factor !== null ? result.overall.profit_factor.toFixed(2) : "—",
              ],
              ["Net Profit", `₹${result.overall.net_profit.toLocaleString("en-IN")}`],
              [
                "Max Drawdown",
                `₹${result.overall.max_drawdown.toLocaleString("en-IN")} (${result.overall.max_drawdown_pct.toFixed(2)}%)`,
              ],
            ].map(([label, val]) => (
              <div key={label} className="rounded-lg border border-terminal-border bg-terminal-card p-3">
                <div className="text-[10px] uppercase text-slate-500">{label}</div>
                <div className="mt-1 font-mono text-base font-bold text-white">{val}</div>
              </div>
            ))}
          </section>

          {result.in_sample && result.out_of_sample && (
            <section className="grid grid-cols-1 gap-4 md:grid-cols-2 text-xs">
              <div className="rounded-lg border border-terminal-border bg-terminal-card p-3.5">
                <div className="font-bold text-slate-200">In-Sample Segment</div>
                <div className="mt-1 font-mono text-slate-400">
                  Trades: {result.in_sample.total_trades} · Win: {result.in_sample.win_rate}% · Net: ₹
                  {result.in_sample.net_profit.toLocaleString("en-IN")} · Max DD: ₹{result.in_sample.max_drawdown}
                </div>
              </div>
              <div className="rounded-lg border border-terminal-border bg-terminal-card p-3.5">
                <div className="font-bold text-sky-300">Out-of-Sample Validation</div>
                <div className="mt-1 font-mono text-slate-400">
                  Trades: {result.out_of_sample.total_trades} · Win: {result.out_of_sample.win_rate}% · Net: ₹
                  {result.out_of_sample.net_profit.toLocaleString("en-IN")} · Max DD: ₹
                  {result.out_of_sample.max_drawdown}
                </div>
              </div>
            </section>
          )}
        </>
      )}

      {/* Equity Curve */}
      <section className="rounded-lg border border-terminal-border bg-[#0b101b] p-3">
        <div className="mb-2 flex items-center justify-between text-xs">
          <span className="font-bold uppercase tracking-wider text-slate-300">Equity Curve</span>
          {result && <span className="text-[11px] text-amber-300">{result.disclaimer}</span>}
        </div>
        <div ref={chartContainerRef} className="w-full" />
      </section>

      {result && (
        <section className="rounded-lg border border-terminal-border bg-terminal-card p-4 text-xs space-y-2">
          <div className="font-bold uppercase tracking-wider text-slate-300">Execution Assumptions</div>
          <ul className="list-disc pl-5 text-slate-400 space-y-0.5">
            {result.execution_assumptions.map((a) => (
              <li key={a}>{a}</li>
            ))}
          </ul>
        </section>
      )}
    </div>
  );
};
