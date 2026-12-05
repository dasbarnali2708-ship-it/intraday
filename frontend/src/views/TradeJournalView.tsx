import React, { useCallback, useEffect, useState } from "react";
import { BookOpen, Save } from "lucide-react";
import { apiClient } from "../services/api";
import type { PaperPerformanceStats, PaperTrade } from "../types/market";

export const TradeJournalView: React.FC = () => {
  const [trades, setTrades] = useState<PaperTrade[]>([]);
  const [stats, setStats] = useState<PaperPerformanceStats | null>(null);
  const [editingId, setEditingId] = useState<number | null>(null);
  const [editNotes, setEditNotes] = useState("");
  const [editScreenshot, setEditScreenshot] = useState("");

  const load = useCallback(async () => {
    const [t, s] = await Promise.all([apiClient.listPaperTrades(), apiClient.getPaperStats()]);
    setTrades(t);
    setStats(s);
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  const handleSaveNotes = async (tradeId: number) => {
    await apiClient.updateJournalEntry(tradeId, { notes: editNotes, screenshot_ref: editScreenshot });
    setEditingId(null);
    await load();
  };

  return (
    <div className="space-y-5">
      {/* Performance Metrics */}
      {stats && (
        <section className="grid grid-cols-2 gap-3 sm:grid-cols-4 lg:grid-cols-7 text-xs">
          {[
            ["Closed Trades", String(stats.total_trades)],
            ["Win Rate", `${stats.win_rate.toFixed(1)}%`],
            ["Net P&L", `₹${stats.net_pnl.toLocaleString("en-IN")}`],
            ["Avg Win", `₹${stats.average_win.toLocaleString("en-IN")}`],
            ["Avg Loss", `₹${stats.average_loss.toLocaleString("en-IN")}`],
            ["Profit Factor", stats.profit_factor !== null ? stats.profit_factor.toFixed(2) : "—"],
            ["Max Drawdown", `₹${stats.max_drawdown.toLocaleString("en-IN")}`],
          ].map(([label, val]) => (
            <div key={label} className="rounded-lg border border-terminal-border bg-terminal-card p-3">
              <div className="text-[10px] uppercase text-slate-500">{label}</div>
              <div className="mt-1 font-mono text-base font-bold text-white">{val}</div>
            </div>
          ))}
        </section>
      )}

      {/* Strategy Performance Breakdown */}
      {stats && stats.strategy_performance.length > 0 && (
        <section className="rounded-lg border border-terminal-border bg-terminal-panel p-4">
          <h3 className="text-xs font-bold uppercase tracking-wider text-slate-300">Strategy Performance</h3>
          <div className="mt-2.5 grid grid-cols-1 gap-2 sm:grid-cols-3 text-xs">
            {stats.strategy_performance.map((sp) => (
              <div key={sp.strategy} className="rounded border border-slate-800 bg-terminal-card p-3">
                <div className="font-semibold text-white">{sp.strategy}</div>
                <div className="mt-1 font-mono text-[11px] text-slate-400">
                  {sp.trades} trades · Win {sp.win_rate.toFixed(1)}% · Net ₹{sp.net_pnl.toLocaleString("en-IN")}
                </div>
              </div>
            ))}
          </div>
        </section>
      )}

      {/* Trade Journal Log */}
      <section className="rounded-lg border border-terminal-border bg-terminal-card p-4">
        <div className="flex items-center gap-2 border-b border-slate-800 pb-2.5">
          <BookOpen className="h-4 w-4 text-emerald-400" />
          <h2 className="text-sm font-bold text-white">Trade Journal</h2>
        </div>

        {trades.length === 0 ? (
          <p className="py-6 text-center text-xs text-slate-400">No paper trades recorded yet.</p>
        ) : (
          <div className="mt-3 overflow-x-auto">
            <table className="w-full min-w-[780px] text-left text-xs">
              <thead>
                <tr className="border-b border-slate-800 text-[11px] uppercase text-slate-400">
                  <th className="py-2 pr-3">Instrument</th>
                  <th className="py-2 pr-3">Entry / Exit</th>
                  <th className="py-2 pr-3">SL / TGT</th>
                  <th className="py-2 pr-3">Net P&amp;L</th>
                  <th className="py-2 pr-3">Strategy &amp; Reason</th>
                  <th className="py-2">Notes / Screenshot</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/70">
                {trades.map((t) => (
                  <tr key={t.id}>
                    <td className="py-2.5 pr-3">
                      <div className="font-bold text-white">
                        {t.symbol} ({t.side} {t.quantity})
                      </div>
                      <div className="text-[10px] text-slate-400">{t.status}</div>
                    </td>
                    <td className="py-2.5 pr-3 font-mono text-slate-200">
                      {t.entry_price.toFixed(2)} → {t.exit_price !== null ? t.exit_price.toFixed(2) : "OPEN"}
                    </td>
                    <td className="py-2.5 pr-3 font-mono text-slate-400">
                      {t.stop_loss.toFixed(2)} / {t.target.toFixed(2)}
                    </td>
                    <td
                      className={`py-2.5 pr-3 font-mono font-bold ${
                        t.net_pnl > 0 ? "text-emerald-400" : t.net_pnl < 0 ? "text-rose-400" : "text-slate-300"
                      }`}
                    >
                      {t.status === "CLOSED" ? `₹${t.net_pnl.toFixed(2)}` : "—"}
                    </td>
                    <td className="py-2.5 pr-3 text-[11px] text-slate-300">
                      <div className="font-semibold">{t.strategy}</div>
                      <div className="text-slate-400">{t.trade_reason || "—"}</div>
                    </td>
                    <td className="py-2.5 text-[11px]">
                      {editingId === t.id ? (
                        <div className="space-y-1">
                          <input
                            type="text"
                            placeholder="Notes"
                            value={editNotes}
                            onChange={(e) => setEditNotes(e.target.value)}
                            className="w-full rounded border border-slate-700 bg-slate-900 px-2 py-1 text-white"
                          />
                          <div className="flex gap-1">
                            <input
                              type="text"
                              placeholder="Screenshot ref/URL"
                              value={editScreenshot}
                              onChange={(e) => setEditScreenshot(e.target.value)}
                              className="w-full rounded border border-slate-700 bg-slate-900 px-2 py-1 text-white"
                            />
                            <button
                              onClick={() => void handleSaveNotes(t.id)}
                              className="inline-flex items-center gap-1 rounded bg-emerald-600 px-2 py-1 text-white"
                            >
                              <Save className="h-3 w-3" />
                            </button>
                          </div>
                        </div>
                      ) : (
                        <button
                          onClick={() => {
                            setEditingId(t.id);
                            setEditNotes(t.notes);
                            setEditScreenshot(t.screenshot_ref);
                          }}
                          className="text-left text-slate-300 hover:text-white"
                        >
                          <div>{t.notes || "Add notes..."}</div>
                          {t.screenshot_ref && <div className="text-sky-400">{t.screenshot_ref}</div>}
                        </button>
                      )}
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
