import React, { useEffect, useRef, useState } from "react";
import {
  ColorType,
  CrosshairMode,
  LineStyle,
  createChart,
  type IChartApi,
  type IPriceLine,
  type ISeriesApi,
  type LineData,
  type SeriesMarker,
  type Time,
  type UTCTimestamp,
  type WhitespaceData,
} from "lightweight-charts";
import type { ChartAnalysisResponse, ChartPreferences, NormalizedCandle } from "../types/market";
import { formatChartTickIst, formatCrosshairIst, formatIstDateTime } from "../utils/time";

interface TradingChartProps {
  analysis: ChartAnalysisResponse | null;
  preferences: ChartPreferences;
}

interface CrosshairReadout {
  open: number;
  high: number;
  low: number;
  close: number;
  volume: number;
  time: number;
}

export const TradingChart: React.FC<TradingChartProps> = ({ analysis, preferences }) => {
  const mainContainerRef = useRef<HTMLDivElement | null>(null);
  const volumeContainerRef = useRef<HTMLDivElement | null>(null);
  const rsiContainerRef = useRef<HTMLDivElement | null>(null);

  const mainChartRef = useRef<IChartApi | null>(null);
  const volumeChartRef = useRef<IChartApi | null>(null);
  const rsiChartRef = useRef<IChartApi | null>(null);

  const candleSeriesRef = useRef<ISeriesApi<"Candlestick"> | null>(null);
  const volumeSeriesRef = useRef<ISeriesApi<"Histogram"> | null>(null);
  const volumeMaSeriesRef = useRef<ISeriesApi<"Line"> | null>(null);
  const emaFastSeriesRef = useRef<ISeriesApi<"Line"> | null>(null);
  const emaMidSeriesRef = useRef<ISeriesApi<"Line"> | null>(null);
  const emaTrendSeriesRef = useRef<ISeriesApi<"Line"> | null>(null);
  const rsiSeriesRef = useRef<ISeriesApi<"Line"> | null>(null);
  const priceLinesRef = useRef<IPriceLine[]>([]);

  const candlesMapRef = useRef<Map<number, NormalizedCandle>>(new Map());
  const [readout, setReadout] = useState<CrosshairReadout | null>(null);

  // Initialize main price chart, dedicated volume pane, & RSI sub-chart ONCE per mount
  useEffect(() => {
    const mainEl = mainContainerRef.current;
    const volEl = volumeContainerRef.current;
    const rsiEl = rsiContainerRef.current;
    if (!mainEl || !volEl || !rsiEl) return;

    const commonLayout = {
      background: { type: ColorType.Solid, color: "#0b101b" },
      textColor: "#94a3b8",
    };

    const sharedTimeScaleOptions = {
      borderColor: "#1e293b",
      timeVisible: true,
      secondsVisible: false,
      tickMarkFormatter: formatChartTickIst,
      rightOffset: 6,
      barSpacing: 8,
      minBarSpacing: 3,
    };

    const mainChart = createChart(mainEl, {
      layout: commonLayout,
      localization: {
        timeFormatter: formatCrosshairIst,
      },
      grid: {
        vertLines: { color: "rgba(30, 41, 59, 0.35)" },
        horzLines: { color: "rgba(30, 41, 59, 0.35)" },
      },
      crosshair: { mode: CrosshairMode.Normal },
      rightPriceScale: {
        borderColor: "#1e293b",
        minimumWidth: 78,
        scaleMargins: { top: 0.1, bottom: 0.08 },
      },
      timeScale: sharedTimeScaleOptions,
      width: mainEl.clientWidth,
      height: 430,
    });

    const candleSeries = mainChart.addCandlestickSeries({
      upColor: "#10b981",
      downColor: "#ef4444",
      borderVisible: false,
      wickUpColor: "#10b981",
      wickDownColor: "#ef4444",
    });

    const emaFast = mainChart.addLineSeries({
      color: preferences.ema_fast_color,
      lineWidth: 2,
      priceLineVisible: false,
      lastValueVisible: true,
    });
    const emaMid = mainChart.addLineSeries({
      color: preferences.ema_mid_color,
      lineWidth: 2,
      priceLineVisible: false,
      lastValueVisible: true,
    });
    const emaTrend = mainChart.addLineSeries({
      color: preferences.ema_trend_color,
      lineWidth: 2,
      priceLineVisible: false,
      lastValueVisible: true,
    });

    const volumeChart = createChart(volEl, {
      layout: commonLayout,
      localization: {
        timeFormatter: formatCrosshairIst,
      },
      grid: {
        vertLines: { color: "rgba(30, 41, 59, 0.35)" },
        horzLines: { color: "rgba(30, 41, 59, 0.35)" },
      },
      crosshair: { mode: CrosshairMode.Normal },
      rightPriceScale: {
        borderColor: "#1e293b",
        minimumWidth: 78,
        scaleMargins: { top: 0.12, bottom: 0.02 },
      },
      timeScale: {
        ...sharedTimeScaleOptions,
        visible: false,
      },
      width: volEl.clientWidth,
      height: 115,
    });

    const volumeSeries = volumeChart.addHistogramSeries({
      priceFormat: { type: "volume" },
      priceLineVisible: false,
    });
    const volumeMaSeries = volumeChart.addLineSeries({
      color: "#f59e0b",
      lineWidth: 1,
      priceLineVisible: false,
      lastValueVisible: false,
    });

    const rsiChart = createChart(rsiEl, {
      layout: commonLayout,
      localization: {
        timeFormatter: formatCrosshairIst,
      },
      grid: {
        vertLines: { color: "rgba(30, 41, 59, 0.35)" },
        horzLines: { color: "rgba(30, 41, 59, 0.35)" },
      },
      rightPriceScale: {
        borderColor: "#1e293b",
        minimumWidth: 78,
      },
      timeScale: sharedTimeScaleOptions,
      width: rsiEl.clientWidth,
      height: 135,
    });

    const rsiSeries = rsiChart.addLineSeries({
      color: "#38bdf8",
      lineWidth: 2,
      priceLineVisible: false,
    });
    rsiSeries.createPriceLine({
      price: 70,
      color: "#ef4444",
      lineWidth: 1,
      lineStyle: LineStyle.Dashed,
      axisLabelVisible: true,
      title: "OB 70",
    });
    rsiSeries.createPriceLine({
      price: 50,
      color: "#475569",
      lineWidth: 1,
      lineStyle: LineStyle.Dotted,
      axisLabelVisible: false,
      title: "50",
    });
    rsiSeries.createPriceLine({
      price: 30,
      color: "#10b981",
      lineWidth: 1,
      lineStyle: LineStyle.Dashed,
      axisLabelVisible: true,
      title: "OS 30",
    });

    // Synchronize time scales cleanly across Price, Volume, and RSI panes
    let syncing = false;
    const syncOtherCharts = (source: IChartApi, range: { from: number; to: number } | null) => {
      if (syncing || !range || candlesMapRef.current.size === 0) return;
      syncing = true;
      try {
        for (const target of [mainChart, volumeChart, rsiChart]) {
          if (target !== source) {
            try {
              target.timeScale().setVisibleLogicalRange(range);
            } catch {
              // Ignore range sync when target series has no points yet
            }
          }
        }
      } finally {
        syncing = false;
      }
    };
    mainChart.timeScale().subscribeVisibleLogicalRangeChange((range) => syncOtherCharts(mainChart, range));
    volumeChart.timeScale().subscribeVisibleLogicalRangeChange((range) => syncOtherCharts(volumeChart, range));
    rsiChart.timeScale().subscribeVisibleLogicalRangeChange((range) => syncOtherCharts(rsiChart, range));

    mainChart.subscribeCrosshairMove((param) => {
      if (!param.time || typeof param.time !== "number") return;
      const bar = candlesMapRef.current.get(param.time);
      if (bar) {
        setReadout({
          open: bar.open,
          high: bar.high,
          low: bar.low,
          close: bar.close,
          volume: bar.volume,
          time: bar.timestamp,
        });
      }
    });

    mainChartRef.current = mainChart;
    volumeChartRef.current = volumeChart;
    rsiChartRef.current = rsiChart;
    candleSeriesRef.current = candleSeries;
    volumeSeriesRef.current = volumeSeries;
    volumeMaSeriesRef.current = volumeMaSeries;
    emaFastSeriesRef.current = emaFast;
    emaMidSeriesRef.current = emaMid;
    emaTrendSeriesRef.current = emaTrend;
    rsiSeriesRef.current = rsiSeries;

    const resizeObserver = new ResizeObserver(() => {
      if (mainContainerRef.current && mainChartRef.current) {
        mainChartRef.current.applyOptions({ width: mainContainerRef.current.clientWidth });
      }
      if (volumeContainerRef.current && volumeChartRef.current) {
        volumeChartRef.current.applyOptions({ width: volumeContainerRef.current.clientWidth });
      }
      if (rsiContainerRef.current && rsiChartRef.current) {
        rsiChartRef.current.applyOptions({ width: rsiContainerRef.current.clientWidth });
      }
    });
    resizeObserver.observe(mainEl);
    resizeObserver.observe(volEl);
    resizeObserver.observe(rsiEl);

    return () => {
      resizeObserver.disconnect();
      mainChart.remove();
      volumeChart.remove();
      rsiChart.remove();
      mainChartRef.current = null;
      volumeChartRef.current = null;
      rsiChartRef.current = null;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // Update series data when analysis changes
  useEffect(() => {
    const candleSeries = candleSeriesRef.current;
    const volumeSeries = volumeSeriesRef.current;
    const volumeMaSeries = volumeMaSeriesRef.current;
    const emaFastSeries = emaFastSeriesRef.current;
    const emaMidSeries = emaMidSeriesRef.current;
    const emaTrendSeries = emaTrendSeriesRef.current;
    const rsiSeries = rsiSeriesRef.current;
    if (
      !candleSeries ||
      !volumeSeries ||
      !volumeMaSeries ||
      !emaFastSeries ||
      !emaMidSeries ||
      !emaTrendSeries ||
      !rsiSeries
    ) {
      return;
    }

    const candles = analysis?.candles ?? [];
    const map = new Map<number, NormalizedCandle>();
    for (const c of candles) map.set(c.timestamp, c);
    candlesMapRef.current = map;

    if (candles.length > 0) {
      const last = candles[candles.length - 1];
      setReadout({
        open: last.open,
        high: last.high,
        low: last.low,
        close: last.close,
        volume: last.volume,
        time: last.timestamp,
      });
    } else {
      setReadout(null);
    }

    candleSeries.setData(
      candles.map((c) => ({
        time: c.timestamp as UTCTimestamp,
        open: c.open,
        high: c.high,
        low: c.low,
        close: c.close,
      }))
    );

    volumeSeries.setData(
      candles.map((c) => ({
        time: c.timestamp as UTCTimestamp,
        value: c.volume,
        color: c.close >= c.open ? "rgba(16, 185, 129, 0.7)" : "rgba(239, 68, 68, 0.7)",
      }))
    );

    const volMaPeriod = 20;
    const volMaData: (LineData<UTCTimestamp> | WhitespaceData<UTCTimestamp>)[] = [];
    let volSum = 0;
    for (let i = 0; i < candles.length; i++) {
      volSum += candles[i].volume;
      if (i >= volMaPeriod) {
        volSum -= candles[i - volMaPeriod].volume;
      }
      if (i >= volMaPeriod - 1 && candles[i].volume > 0) {
        volMaData.push({
          time: candles[i].timestamp as UTCTimestamp,
          value: volSum / volMaPeriod,
        });
      } else {
        volMaData.push({ time: candles[i].timestamp as UTCTimestamp });
      }
    }
    volumeMaSeries.setData(volMaData);

    const ind = analysis?.indicators;
    const toLine = (
      pts: { timestamp: number; value: number | null }[] | undefined
    ): (LineData<UTCTimestamp> | WhitespaceData<UTCTimestamp>)[] =>
      (pts ?? []).map((p) =>
        p.value !== null
          ? { time: p.timestamp as UTCTimestamp, value: p.value }
          : { time: p.timestamp as UTCTimestamp }
      );

    emaFastSeries.setData(toLine(ind?.ema_fast));
    emaMidSeries.setData(toLine(ind?.ema_mid));
    emaTrendSeries.setData(toLine(ind?.ema_trend));
    rsiSeries.setData(toLine(ind?.rsi));

    if (candles.length > 0) {
      // Show latest ~80 candles cleanly spaced instead of squishing 300 bars together
      const fromIdx = Math.max(0, candles.length - 80);
      const toIdx = candles.length + 4;
      mainChartRef.current?.timeScale().setVisibleLogicalRange({ from: fromIdx, to: toIdx });
      volumeChartRef.current?.timeScale().setVisibleLogicalRange({ from: fromIdx, to: toIdx });
      rsiChartRef.current?.timeScale().setVisibleLogicalRange({ from: fromIdx, to: toIdx });
    }
  }, [analysis]);

  // Immediately update visibility, custom colors, and Support/Resistance/PDH/PDL overlays without reinitializing chart
  useEffect(() => {
    if (preferences.show_volume && volumeContainerRef.current && volumeChartRef.current) {
      volumeChartRef.current.applyOptions({ width: volumeContainerRef.current.clientWidth });
    }
    if (preferences.show_rsi && rsiContainerRef.current && rsiChartRef.current) {
      rsiChartRef.current.applyOptions({ width: rsiContainerRef.current.clientWidth });
    }
    emaFastSeriesRef.current?.applyOptions({
      visible: preferences.show_ema_fast,
      color: preferences.ema_fast_color,
    });
    emaMidSeriesRef.current?.applyOptions({
      visible: preferences.show_ema_mid,
      color: preferences.ema_mid_color,
    });
    emaTrendSeriesRef.current?.applyOptions({
      visible: preferences.show_ema_trend,
      color: preferences.ema_trend_color,
    });
    volumeSeriesRef.current?.applyOptions({
      visible: preferences.show_volume,
    });
    volumeMaSeriesRef.current?.applyOptions({
      visible: preferences.show_volume,
    });

    const candleSeries = candleSeriesRef.current;
    if (!candleSeries) return;

    for (const line of priceLinesRef.current) {
      candleSeries.removePriceLine(line);
    }
    priceLinesRef.current = [];

    if (!analysis || analysis.candles.length === 0) {
      candleSeries.setMarkers([]);
      return;
    }

    const lastClose = analysis.candles[analysis.candles.length - 1].close;
    const sr = analysis.support_resistance;
    if (sr) {
      // Keep only the nearest 2 Support & nearest 2 Resistance levels (preferring MAJOR) to prevent clutter
      const supports = sr.levels
        .filter((l) => l.kind === "SUPPORT" && preferences.show_support)
        .sort((a, b) => Math.abs(a.price - lastClose) - Math.abs(b.price - lastClose))
        .slice(0, 2);
      const resistances = sr.levels
        .filter((l) => l.kind === "RESISTANCE" && preferences.show_resistance)
        .sort((a, b) => Math.abs(a.price - lastClose) - Math.abs(b.price - lastClose))
        .slice(0, 2);

      for (const lvl of [...supports, ...resistances]) {
        const line = candleSeries.createPriceLine({
          price: lvl.price,
          color: lvl.kind === "SUPPORT" ? "rgba(16, 185, 129, 0.7)" : "rgba(244, 63, 94, 0.7)",
          lineWidth: lvl.strength === "MAJOR" ? 2 : 1,
          lineStyle: lvl.strength === "MAJOR" ? LineStyle.Solid : LineStyle.Dotted,
          axisLabelVisible: true,
          title: lvl.kind === "SUPPORT" ? "SUP" : "RES",
        });
        priceLinesRef.current.push(line);
      }

      if (preferences.show_pdh_pdl) {
        if (sr.pdh !== null) {
          priceLinesRef.current.push(
            candleSeries.createPriceLine({
              price: sr.pdh,
              color: "rgba(251, 146, 60, 0.8)",
              lineWidth: 1,
              lineStyle: LineStyle.Dashed,
              axisLabelVisible: true,
              title: "PDH",
            })
          );
        }
        if (sr.pdl !== null) {
          priceLinesRef.current.push(
            candleSeries.createPriceLine({
              price: sr.pdl,
              color: "rgba(56, 189, 248, 0.8)",
              lineWidth: 1,
              lineStyle: LineStyle.Dashed,
              axisLabelVisible: true,
              title: "PDL",
            })
          );
        }
      }
    }

    // Phase 6 SMC Overlays directly on the unified chart instance (capped to recent bars for clarity)
    const smc = analysis.smc;
    const markerMap = new Map<string, SeriesMarker<Time>>();
    const putMarker = (m: SeriesMarker<Time>) => {
      const k = `${String(m.time)}:${m.position}`;
      markerMap.set(k, m);
    };

    if (smc) {
      for (const sp of smc.swings.slice(-6)) {
        putMarker({
          time: sp.timestamp as UTCTimestamp,
          position: sp.kind === "HIGH" ? "aboveBar" : "belowBar",
          color: sp.kind === "HIGH" ? "#fb7185" : "#34d399",
          shape: sp.kind === "HIGH" ? "arrowDown" : "arrowUp",
          text: sp.structure_tag,
        });
      }

      if (preferences.show_bos) {
        for (const ev of smc.bos_events.slice(-4)) {
          putMarker({
            time: ev.timestamp as UTCTimestamp,
            position: ev.direction === "BULLISH" ? "aboveBar" : "belowBar",
            color: ev.direction === "BULLISH" ? "#22c55e" : "#ef4444",
            shape: "circle",
            text: "BOS",
          });
        }
      }

      if (preferences.show_choch) {
        for (const ev of smc.choch_events.filter((c) => c.status === "CONFIRMED").slice(-3)) {
          putMarker({
            time: ev.timestamp as UTCTimestamp,
            position: ev.direction === "BULLISH" ? "aboveBar" : "belowBar",
            color: "#eab308",
            shape: "square",
            text: "CHoCH",
          });
        }
      }

      if (preferences.show_order_blocks) {
        const obs = [smc.nearest_bullish_ob, smc.nearest_bearish_ob].filter(
          (o): o is NonNullable<typeof o> => o !== null
        );
        for (const ob of obs) {
          const color = ob.direction === "BULLISH" ? "rgba(45, 212, 191, 0.75)" : "rgba(251, 113, 133, 0.75)";
          priceLinesRef.current.push(
            candleSeries.createPriceLine({
              price: ob.high,
              color,
              lineWidth: 1,
              lineStyle: LineStyle.Dashed,
              axisLabelVisible: true,
              title: ob.direction === "BULLISH" ? "Bull OB" : "Bear OB",
            }),
            candleSeries.createPriceLine({
              price: ob.low,
              color: "rgba(148, 163, 184, 0.35)",
              lineWidth: 1,
              lineStyle: LineStyle.Dotted,
              axisLabelVisible: false,
              title: "",
            })
          );
        }
      }

      if (preferences.show_fvg) {
        const fvgs = [smc.nearest_bullish_fvg, smc.nearest_bearish_fvg].filter(
          (f): f is NonNullable<typeof f> => f !== null
        );
        for (const fvg of fvgs) {
          const color = fvg.direction === "BULLISH" ? "rgba(56, 189, 248, 0.65)" : "rgba(192, 132, 252, 0.65)";
          priceLinesRef.current.push(
            candleSeries.createPriceLine({
              price: fvg.top,
              color,
              lineWidth: 1,
              lineStyle: LineStyle.Dotted,
              axisLabelVisible: true,
              title: fvg.direction === "BULLISH" ? "Bull FVG" : "Bear FVG",
            }),
            candleSeries.createPriceLine({
              price: fvg.bottom,
              color,
              lineWidth: 1,
              lineStyle: LineStyle.Dotted,
              axisLabelVisible: false,
              title: "",
            })
          );
        }
      }

      if (preferences.show_premium_discount && smc.premium_discount) {
        const pd = smc.premium_discount;
        priceLinesRef.current.push(
          candleSeries.createPriceLine({
            price: pd.equilibrium,
            color: "rgba(234, 179, 8, 0.7)",
            lineWidth: 1,
            lineStyle: LineStyle.LargeDashed,
            axisLabelVisible: true,
            title: "EQ 50%",
          })
        );
      }
    }

    // Phase 7 Liquidity Overlays (only nearest UNSWEPT BSL/SSL pools & recent CONFIRMED sweeps)
    const liq = analysis.liquidity;
    if (liq) {
      const unsweptBsl = liq.levels
        .filter((l) => l.side === "BSL" && l.status === "UNSWEPT")
        .filter((l) => (l.pool_type === "EQUAL_HIGHS" ? preferences.show_equal_highs : preferences.show_bsl))
        .sort((a, b) => Math.abs(a.price - lastClose) - Math.abs(b.price - lastClose))
        .slice(0, 2);

      const unsweptSsl = liq.levels
        .filter((l) => l.side === "SSL" && l.status === "UNSWEPT")
        .filter((l) => (l.pool_type === "EQUAL_LOWS" ? preferences.show_equal_lows : preferences.show_ssl))
        .sort((a, b) => Math.abs(a.price - lastClose) - Math.abs(b.price - lastClose))
        .slice(0, 2);

      for (const lvl of [...unsweptBsl, ...unsweptSsl]) {
        const isEqh = lvl.pool_type === "EQUAL_HIGHS";
        const isEql = lvl.pool_type === "EQUAL_LOWS";
        const baseColor = isEqh
          ? "rgba(251, 191, 36, 0.75)"
          : isEql
            ? "rgba(34, 211, 238, 0.75)"
            : lvl.side === "BSL"
              ? "rgba(249, 115, 22, 0.7)"
              : "rgba(6, 182, 212, 0.7)";

        priceLinesRef.current.push(
          candleSeries.createPriceLine({
            price: lvl.price,
            color: baseColor,
            lineWidth: 1,
            lineStyle: LineStyle.Dashed,
            axisLabelVisible: true,
            title: lvl.label,
          })
        );
      }

      if (preferences.show_liquidity_sweep) {
        const confirmedSweeps = liq.sweeps.filter((s) => s.confirmation_status === "CONFIRMED").slice(-4);
        for (const sw of confirmedSweeps) {
          putMarker({
            time: sw.sweep_candle_timestamp as UTCTimestamp,
            position: sw.sweep_type === "BSL_SWEEP" ? "aboveBar" : "belowBar",
            color: sw.sweep_type === "BSL_SWEEP" ? "#f97316" : "#06b6d4",
            shape: sw.sweep_type === "BSL_SWEEP" ? "arrowDown" : "arrowUp",
            text: sw.label,
          });
        }
      }
    }

    const markers = Array.from(markerMap.values()).sort((a, b) => Number(a.time) - Number(b.time));
    candleSeries.setMarkers(markers);
  }, [analysis, preferences]);

  return (
    <div className="overflow-hidden rounded-lg border border-terminal-border bg-[#0b101b]">
      {/* Live Crosshair OHLCV Legend Bar */}
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-800 px-3 py-2 text-xs">
        <div className="flex flex-wrap items-center gap-3 font-mono tabular-nums">
          <span className="font-bold text-white">{analysis?.symbol ?? "—"}</span>
          {readout && (
            <span className="rounded bg-slate-800/80 px-1.5 py-0.5 text-[10px] text-sky-300">
              {formatIstDateTime(readout.time)}
            </span>
          )}
          <span className="text-slate-400">
            O <span className="text-slate-200">{readout ? readout.open.toFixed(2) : "—"}</span>
          </span>
          <span className="text-slate-400">
            H <span className="text-emerald-400">{readout ? readout.high.toFixed(2) : "—"}</span>
          </span>
          <span className="text-slate-400">
            L <span className="text-rose-400">{readout ? readout.low.toFixed(2) : "—"}</span>
          </span>
          <span className="text-slate-400">
            C <span className="text-white">{readout ? readout.close.toFixed(2) : "—"}</span>
          </span>
          <span className="text-slate-400">
            V <span className="text-slate-200">{readout ? readout.volume.toLocaleString("en-IN") : "—"}</span>
          </span>
        </div>

        <div className="flex flex-wrap items-center gap-3 font-mono text-[11px] tabular-nums">
          {preferences.show_ema_fast && (
            <span style={{ color: preferences.ema_fast_color }}>
              EMA{preferences.params.ema_fast_period}:{" "}
              {analysis?.indicators?.ema_summary.ema_fast_current?.toFixed(2) ?? "—"}
            </span>
          )}
          {preferences.show_ema_mid && (
            <span style={{ color: preferences.ema_mid_color }}>
              EMA{preferences.params.ema_mid_period}:{" "}
              {analysis?.indicators?.ema_summary.ema_mid_current?.toFixed(2) ?? "—"}
            </span>
          )}
          {preferences.show_ema_trend && (
            <span style={{ color: preferences.ema_trend_color }}>
              EMA{preferences.params.ema_trend_period}:{" "}
              {analysis?.indicators?.ema_summary.ema_trend_current?.toFixed(2) ?? "—"}
            </span>
          )}
        </div>
      </div>

      <div className="relative">
        <div ref={mainContainerRef} className="w-full" />
        {(!analysis || analysis.candles.length === 0) && (
          <div className="pointer-events-none absolute inset-0 flex flex-col items-center justify-center bg-[#0b101b]/80 p-4 text-center">
            <p className="text-sm font-semibold text-slate-200">
              No candle series available for {analysis?.symbol ?? "selected instrument"}
            </p>
            <p className="mt-1 max-w-md text-xs text-slate-400">
              {analysis?.missing_reason ??
                "Configure an authorized broker/vendor feed in .env, or import historical OHLCV JSON bars above to inspect indicators and Support/Resistance."}
            </p>
          </div>
        )}
      </div>

      <div className={preferences.show_volume ? "border-t border-slate-800" : "hidden"}>
        <div className="flex flex-wrap items-center justify-between gap-2 px-3 py-1 text-[10px] text-slate-400">
          <div className="flex items-center gap-2">
            <span>Volume (20 SMA)</span>
            {analysis &&
              analysis.candles.length > 0 &&
              analysis.candles.every((c) => c.volume <= 0) && (
                <span className="rounded bg-amber-500/15 px-1.5 py-0.5 text-[10px] font-medium text-amber-300">
                  {analysis.volume_source_note ??
                    "Spot index has no direct volume — select a stock (e.g. RELIANCE, HDFCBANK) to see real volume bars"}
                </span>
              )}
          </div>
          <span className="font-mono text-amber-300">
            Vol: {readout ? readout.volume.toLocaleString("en-IN") : "—"}
          </span>
        </div>
        <div ref={volumeContainerRef} className="w-full" />
      </div>

      <div className={preferences.show_rsi ? "border-t border-slate-800" : "hidden"}>
        <div className="flex items-center justify-between px-3 py-1 text-[10px] text-slate-400">
          <span>
            RSI ({preferences.params.rsi_period}) · OB {preferences.params.rsi_overbought} / OS{" "}
            {preferences.params.rsi_oversold}
          </span>
          <span className="font-mono text-sky-400">
            Current: {analysis?.indicators?.rsi_summary.current?.toFixed(2) ?? "—"}
          </span>
        </div>
        <div ref={rsiContainerRef} className="w-full" />
      </div>
    </div>
  );
};
