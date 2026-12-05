import React, { useCallback, useEffect, useState } from "react";
import { Bell, BellRing, Plus, Trash2, Volume2 } from "lucide-react";
import { apiClient } from "../services/api";
import type { AlertConditionType, AlertRule, Timeframe, TriggeredAlert, Watchlist } from "../types/market";

const CONDITION_TYPES: AlertConditionType[] = [
  "PRICE_ABOVE",
  "PRICE_BELOW",
  "EMA_CROSS_BULLISH",
  "EMA_CROSS_BEARISH",
  "RSI_OVERBOUGHT",
  "RSI_OVERSOLD",
  "VOLUME_SPIKE",
  "BOS",
  "CHOCH",
  "BSL_SWEEP",
  "SSL_SWEEP",
  "FVG_REACTION",
  "OB_REACTION",
  "SR_BREAKOUT",
];

function playAlertBeep(): void {
  try {
    const AudioCtx = window.AudioContext || (window as unknown as { webkitAudioContext: typeof AudioContext }).webkitAudioContext;
    const ctx = new AudioCtx();
    const osc = ctx.createOscillator();
    const gain = ctx.createGain();
    osc.type = "sine";
    osc.frequency.value = 880;
    gain.gain.value = 0.08;
    osc.connect(gain);
    gain.connect(ctx.destination);
    osc.start();
    osc.stop(ctx.currentTime + 0.15);
  } catch {
    // Ignore audio context restriction
  }
}

export const WatchlistView: React.FC<{ onOpenChart: (symbol: string) => void }> = ({ onOpenChart }) => {
  const [watchlists, setWatchlists] = useState<Watchlist[]>([]);
  const [activeId, setActiveId] = useState<number | null>(null);
  const [newWlName, setNewWlName] = useState("");
  const [newSymbol, setNewSymbol] = useState("");
  const [rules, setRules] = useState<AlertRule[]>([]);
  const [triggered, setTriggered] = useState<TriggeredAlert[]>([]);
  const [soundEnabled, setSoundEnabled] = useState(false);

  // New alert form
  const [alertSymbol, setAlertSymbol] = useState("NIFTY 50");
  const [alertTf, setAlertTf] = useState<Timeframe>("5m");
  const [alertCond, setAlertCond] = useState<AlertConditionType>("BSL_SWEEP");
  const [alertThreshold, setAlertThreshold] = useState("");

  const loadAll = useCallback(async () => {
    const [wls, rls] = await Promise.all([apiClient.listWatchlists(), apiClient.listAlertRules()]);
    setWatchlists(wls);
    setRules(rls);
    if (wls.length > 0 && activeId === null) {
      setActiveId(wls[0].id);
    }
  }, [activeId]);

  useEffect(() => {
    void loadAll();
  }, [loadAll]);

  const activeWatchlist = watchlists.find((w) => w.id === activeId) ?? watchlists[0] ?? null;

  const handleCreateWatchlist = async () => {
    if (!newWlName.trim()) return;
    const created = await apiClient.createWatchlist(newWlName.trim(), []);
    setNewWlName("");
    setActiveId(created.id);
    await loadAll();
  };

  const handleAddSymbol = async () => {
    if (!activeWatchlist || !newSymbol.trim()) return;
    const nextSymbols = Array.from(new Set([...activeWatchlist.symbols, newSymbol.trim().toUpperCase()]));
    await apiClient.updateWatchlist(activeWatchlist.id, nextSymbols);
    setNewSymbol("");
    await loadAll();
  };

  const handleRemoveSymbol = async (sym: string) => {
    if (!activeWatchlist) return;
    await apiClient.updateWatchlist(
      activeWatchlist.id,
      activeWatchlist.symbols.filter((s) => s !== sym)
    );
    await loadAll();
  };

  const handleCreateAlert = async () => {
    if (!activeWatchlist) return;
    await apiClient.createAlertRule({
      watchlist_id: activeWatchlist.id,
      symbol: alertSymbol,
      timeframe: alertTf,
      condition_type: alertCond,
      threshold_value: alertThreshold ? Number(alertThreshold) : null,
    });
    setAlertThreshold("");
    await loadAll();
  };

  const handleEvaluateAlerts = async () => {
    const hits = await apiClient.evaluateAlerts();
    if (hits.length > 0) {
      setTriggered((prev) => [...hits, ...prev].slice(0, 50));
      if (soundEnabled) playAlertBeep();
      if ("Notification" in window && Notification.permission === "granted") {
        for (const h of hits) {
          new Notification(`Intraday Alert: ${h.symbol}`, { body: h.message });
        }
      }
    }
    await loadAll();
  };

  const requestNotifications = async () => {
    if ("Notification" in window && Notification.permission === "default") {
      await Notification.requestPermission();
    }
  };

  return (
    <div className="space-y-5">
      {/* Multi-Watchlist Header */}
      <section className="rounded-lg border border-terminal-border bg-terminal-panel p-4 space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h2 className="text-sm font-bold text-white">Multi-Watchlist Manager</h2>
          <div className="flex items-center gap-2">
            <input
              type="text"
              placeholder="New watchlist name..."
              value={newWlName}
              onChange={(e) => setNewWlName(e.target.value)}
              className="rounded border border-slate-700 bg-terminal-card px-2.5 py-1.5 text-xs text-white"
            />
            <button
              onClick={() => void handleCreateWatchlist()}
              className="inline-flex items-center gap-1 rounded bg-emerald-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-emerald-500"
            >
              <Plus className="h-3.5 w-3.5" /> Create
            </button>
          </div>
        </div>

        <div className="flex flex-wrap gap-2">
          {watchlists.map((w) => (
            <button
              key={w.id}
              onClick={() => setActiveId(w.id)}
              className={`rounded border px-3 py-1 text-xs font-semibold ${
                activeWatchlist?.id === w.id
                  ? "border-emerald-500/40 bg-emerald-500/15 text-emerald-300"
                  : "border-slate-800 bg-terminal-card text-slate-400 hover:text-white"
              }`}
            >
              {w.name} ({w.symbols.length})
            </button>
          ))}
        </div>
      </section>

      {activeWatchlist && (
        <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
          {/* Symbols */}
          <section className="rounded-lg border border-terminal-border bg-terminal-card p-4 space-y-3">
            <div className="flex items-center justify-between">
              <h3 className="text-xs font-bold uppercase tracking-wider text-white">
                {activeWatchlist.name} Symbols
              </h3>
              <div className="flex gap-1.5">
                <input
                  type="text"
                  placeholder="Add symbol (e.g. TCS)"
                  value={newSymbol}
                  onChange={(e) => setNewSymbol(e.target.value)}
                  className="w-36 rounded border border-slate-700 bg-slate-900 px-2 py-1 text-xs text-white"
                />
                <button
                  onClick={() => void handleAddSymbol()}
                  className="rounded border border-emerald-500/40 bg-emerald-500/15 px-2.5 py-1 text-xs font-semibold text-emerald-300"
                >
                  Add
                </button>
              </div>
            </div>

            <div className="divide-y divide-slate-800/70">
              {activeWatchlist.symbols.map((sym) => (
                <div key={sym} className="flex items-center justify-between py-2 text-xs">
                  <button
                    onClick={() => onOpenChart(sym)}
                    className="font-semibold text-slate-200 hover:text-emerald-400"
                  >
                    {sym} →
                  </button>
                  <button
                    onClick={() => void handleRemoveSymbol(sym)}
                    className="text-slate-500 hover:text-rose-400"
                    aria-label={`Remove ${sym}`}
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                  </button>
                </div>
              ))}
            </div>
          </section>

          {/* Alert Rules & Deduplicated Notifications */}
          <section className="rounded-lg border border-terminal-border bg-terminal-card p-4 space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-1.5">
                <BellRing className="h-4 w-4 text-amber-400" />
                <h3 className="text-xs font-bold uppercase tracking-wider text-white">Deduplicated Alert Engine</h3>
              </div>
              <div className="flex items-center gap-2">
                <button
                  onClick={() => void requestNotifications()}
                  className="inline-flex items-center gap-1 rounded border border-slate-700 bg-slate-900 px-2 py-1 text-[11px] text-slate-300 hover:text-white"
                >
                  <Bell className="h-3 w-3" /> Browser Notify
                </button>
                <button
                  onClick={() => setSoundEnabled((s) => !s)}
                  className={`inline-flex items-center gap-1 rounded border px-2 py-1 text-[11px] ${
                    soundEnabled
                      ? "border-emerald-500/40 bg-emerald-500/15 text-emerald-300"
                      : "border-slate-700 bg-slate-900 text-slate-400"
                  }`}
                >
                  <Volume2 className="h-3 w-3" /> Sound {soundEnabled ? "ON" : "OFF"}
                </button>
                <button
                  onClick={() => void handleEvaluateAlerts()}
                  className="rounded bg-sky-600 px-2.5 py-1 text-[11px] font-semibold text-white hover:bg-sky-500"
                >
                  Check Alerts
                </button>
              </div>
            </div>

            <div className="grid grid-cols-2 gap-2 sm:grid-cols-4 text-xs">
              <input
                type="text"
                value={alertSymbol}
                onChange={(e) => setAlertSymbol(e.target.value.toUpperCase())}
                placeholder="Symbol"
                className="rounded border border-slate-700 bg-slate-900 px-2 py-1 text-white"
              />
              <select
                value={alertTf}
                onChange={(e) => setAlertTf(e.target.value as Timeframe)}
                className="rounded border border-slate-700 bg-slate-900 px-2 py-1 text-white"
              >
                {(["1m", "3m", "5m", "15m", "30m", "1h", "1d"] as Timeframe[]).map((tf) => (
                  <option key={tf} value={tf}>
                    {tf}
                  </option>
                ))}
              </select>
              <select
                value={alertCond}
                onChange={(e) => setAlertCond(e.target.value as AlertConditionType)}
                className="rounded border border-slate-700 bg-slate-900 px-2 py-1 text-white"
              >
                {CONDITION_TYPES.map((c) => (
                  <option key={c} value={c}>
                    {c.replace(/_/g, " ")}
                  </option>
                ))}
              </select>
              <div className="flex gap-1">
                <input
                  type="number"
                  placeholder="Price"
                  value={alertThreshold}
                  onChange={(e) => setAlertThreshold(e.target.value)}
                  className="w-full rounded border border-slate-700 bg-slate-900 px-2 py-1 text-white"
                />
                <button
                  onClick={() => void handleCreateAlert()}
                  className="rounded bg-emerald-600 px-2.5 py-1 text-xs font-semibold text-white"
                >
                  +
                </button>
              </div>
            </div>

            <div className="space-y-1.5 text-xs">
              {rules.map((r) => (
                <div key={r.id} className="flex items-center justify-between rounded bg-slate-900/70 px-2.5 py-1.5">
                  <span className="text-slate-200">
                    <strong>{r.symbol}</strong> ({r.timeframe}) · {r.condition_type.replace(/_/g, " ")}
                    {r.threshold_value !== null ? ` @ ${r.threshold_value}` : ""}
                  </span>
                  <button
                    onClick={async () => {
                      await apiClient.deleteAlertRule(r.id);
                      await loadAll();
                    }}
                    className="text-slate-500 hover:text-rose-400"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                  </button>
                </div>
              ))}
            </div>

            {triggered.length > 0 && (
              <div className="border-t border-slate-800 pt-2 space-y-1">
                <div className="text-[10px] font-bold uppercase text-amber-300">Triggered Alerts</div>
                {triggered.map((t) => (
                  <div key={t.event_key} className="rounded bg-amber-500/10 px-2 py-1 text-[11px] text-amber-200">
                    {t.message}
                  </div>
                ))}
              </div>
            )}
          </section>
        </div>
      )}
    </div>
  );
};
