import React, { useCallback, useEffect, useState } from "react";
import { BarChart3, CheckCircle2, Lock } from "lucide-react";
import { apiClient } from "../services/api";
import type { PaperPerformanceStats, PaperTrade } from "../types/market";

export const PaperTradingView: React.FC = () => {
  const [trades, setTrades] = useState<PaperTrade[]>([]);
  const [stats, setStats] = useState<PaperPerformanceStats | null>(null);
  const [symbol, setSymbol] = useState("RELIANCE");
  const [exchange, setExchange] = useState<"NSE" | "BSE">("NSE");
  const [side, setSide] = useState<"BUY" | "SELL">("BUY");
  const [quantity, setQuantity] = useState(50);
  const [entryPrice, setEntryPrice] = useState(1250);
  const [stopLoss, setStopLoss] = useState(1235);
  const [target, setTarget] = useState(1280);
  const [strategy, setStrategy] = useState("SMC + Liquidity Sweep");
  const [tradeReason, setTradeReason] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [exitInputs, setExitInputs] = useState<Record<number, string>>({});

  const load = useCallback(async () => {
    const [t, s] = await Promise.all([apiClient.listPaperTrades(), apiClient.getPaperStats()]);
    setTrades(t);
    setStats(s);
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  const handlePlaceOrder = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    try {
      await apiClient.placePaperOrder({
        symbol,
        exchange,
        side,
        quantity,
        entry_price: entryPrice,
        stop_loss: stopLoss,
        target,
        strategy,
        trade_reason: tradeReason,
        screenshot_ref: "",
        notes: "",
      });
      setTradeReason("");
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Order rejected");
    }
  };

  const handleClose = async (trade: PaperTrade) => {
    const exitPrice = Number(exitInputs[trade.id] ?? trade.target);
    if (!exitPrice || exitPrice <= 0) return;
    setError(null);
    try {
      await apiClient.closePaperOrder(trade.id, exitPrice);
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to close position");
    }
  };

  const openTrades = trades.filter((t) => t.status === "OPEN");

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-emerald-500/25 bg-emerald-500/10 p-3.5 text-xs text-emerald-200">
        <div className="flex items-center gap-2">
          <Lock className="h-4 w-4 text-emerald-400" />
          <span>
            <strong>Simulated Paper Trading Mode:</strong> Live broker execution is{" "}
            <strong>{stats?.live_order_execution_enabled ? "ENABLED" : "DISABLED"}</strong>. Adverse slippage and
            NSE/BSE transaction charges are applied realistically.
          </span>
        </div>
        {stats && (
          <div className="font-mono font-bold">
            Net P&amp;L: ₹{stats.net_pnl.toLocaleString("en-IN")} · Win Rate: {stats.win_rate}%
          </div>
        )}
      </div>

      <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
        {/* Order Ticket */}
        <form
          onSubmit={handlePlaceOrder}
          className="lg:col-span-5 rounded-lg border border-terminal-border bg-terminal-panel p-4 space-y-3"
        >
          <div className="flex items-center gap-2 border-b border-slate-800 pb-2">
            <BarChart3 className="h-4 w-4 text-sky-400" />
            <h2 className="text-sm font-bold text-white">Paper Order Ticket</h2>
          </div>

          <div className="grid grid-cols-2 gap-2.5 text-xs">
            <label className="space-y-1">
              <span className="text-slate-400">Symbol</span>
              <input
                type="text"
                value={symbol}
                onChange={(e) => setSymbol(e.target.value.toUpperCase())}
                className="w-full rounded border border-slate-700 bg-terminal-card px-2 py-1.5 font-semibold text-white"
              />
            </label>
            <label className="space-y-1">
              <span className="text-slate-400">Exchange / Side</span>
              <div className="flex gap-1.5">
                <select
                  value={exchange}
                  onChange={(e) => setExchange(e.target.value as "NSE" | "BSE")}
                  className="w-1/2 rounded border border-slate-700 bg-terminal-card px-2 py-1.5 text-white"
                >
                  <option value="NSE">NSE</option>
                  <option value="BSE">BSE</option>
                </select>
                <select
                  value={side}
                  onChange={(e) => setSide(e.target.value as "BUY" | "SELL")}
                  className="w-1/2 rounded border border-slate-700 bg-terminal-card px-2 py-1.5 text-white"
                >
                  <option value="BUY">BUY</option>
                  <option value="SELL">SELL</option>
                </select>
              </div>
            </label>
            <label className="space-y-1">
              <span className="text-slate-400">Quantity</span>
              <input
                type="number"
                value={quantity}
                onChange={(e) => setQuantity(Math.max(1, Number(e.target.value) || 1))}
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
            <label className="col-span-2 space-y-1">
              <span className="text-slate-400">Strategy</span>
              <input
                type="text"
                value={strategy}
                onChange={(e) => setStrategy(e.target.value)}
                className="w-full rounded border border-slate-700 bg-terminal-card px-2 py-1.5 text-white"
              />
            </label>
            <label className="col-span-2 space-y-1">
              <span className="text-slate-400">Trade Reason</span>
              <input
                type="text"
                placeholder="e.g. Confirmed SSL sweep + Bullish BOS"
                value={tradeReason}
                onChange={(e) => setTradeReason(e.target.value)}
                className="w-full rounded border border-slate-700 bg-terminal-card px-2 py-1.5 text-white"
              />
            </label>
          </div>

          {error && (
            <div className="rounded border border-rose-500/30 bg-rose-500/10 p-2 text-xs text-rose-300">{error}</div>
          )}

          <button
            type="submit"
            className="w-full rounded bg-emerald-600 py-2 text-xs font-bold text-white hover:bg-emerald-500"
          >
            Place Simulated Paper Order
          </button>
        </form>

        {/* Open Paper Positions */}
        <section className="lg:col-span-7 rounded-lg border border-terminal-border bg-terminal-card p-4 space-y-3">
          <h3 className="text-xs font-bold uppercase tracking-wider text-white">
            Open Paper Positions ({openTrades.length})
          </h3>
          {openTrades.length === 0 ? (
            <p className="py-6 text-center text-xs text-slate-400">No open paper positions.</p>
          ) : (
            <div className="space-y-2.5">
              {openTrades.map((t) => (
                <div
                  key={t.id}
                  className="flex flex-wrap items-center justify-between gap-3 rounded border border-slate-800 bg-slate-900/60 p-3 text-xs"
                >
                  <div>
                    <div className="flex items-center gap-2">
                      <span
                        className={`rounded px-1.5 py-0.5 text-[10px] font-bold ${
                          t.side === "BUY" ? "bg-emerald-500/20 text-emerald-300" : "bg-rose-500/20 text-rose-300"
                        }`}
                      >
                        {t.side}
                      </span>
                      <span className="font-bold text-white">
                        {t.symbol} ({t.exchange}) × {t.quantity}
                      </span>
                    </div>
                    <div className="mt-1 font-mono text-[11px] text-slate-400">
                      Exec Entry: {t.entry_price.toFixed(2)} · SL: {t.stop_loss.toFixed(2)} · TGT:{" "}
                      {t.target.toFixed(2)}
                    </div>
                  </div>
                  <div className="flex items-center gap-2">
                    <input
                      type="number"
                      step={0.05}
                      value={exitInputs[t.id] ?? String(t.target)}
                      onChange={(e) => setExitInputs((p) => ({ ...p, [t.id]: e.target.value }))}
                      className="w-24 rounded border border-slate-700 bg-slate-950 px-2 py-1 font-mono text-xs text-white"
                    />
                    <button
                      onClick={() => void handleClose(t)}
                      className="inline-flex items-center gap-1 rounded bg-sky-600 px-2.5 py-1 text-xs font-semibold text-white hover:bg-sky-500"
                    >
                      <CheckCircle2 className="h-3.5 w-3.5" /> Close
                    </button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </section>
      </div>
    </div>
  );
};
