import React, { useState } from "react";
import { CheckCircle2, KeyRound, ServerCrash } from "lucide-react";
import { DataStatusBadge, SessionBadge } from "../components/StatusBadges";
import { formatTimestamp } from "../components/QuoteCard";
import type { DataSourceHealth, HealthResponse } from "../types/market";

interface SettingsSourcesViewProps {
  sources: DataSourceHealth[];
  health: HealthResponse | null;
  onToggleSource: (adapterId: string, enabled: boolean) => Promise<void>;
  onToggleDemoMode: (enabled: boolean) => Promise<void>;
}

export const SettingsSourcesView: React.FC<SettingsSourcesViewProps> = ({
  sources,
  health,
  onToggleSource,
  onToggleDemoMode,
}) => {
  const [busyId, setBusyId] = useState<string | null>(null);

  const handleToggle = async (src: DataSourceHealth) => {
    setBusyId(src.adapter_id);
    try {
      await onToggleSource(src.adapter_id, !src.enabled);
    } finally {
      setBusyId(null);
    }
  };

  return (
    <div className="space-y-6">
      {/* Backend Runtime & Compliance Summary */}
      <div className="rounded-lg border border-terminal-border bg-terminal-panel p-4">
        <h2 className="text-sm font-bold text-white">Centralized Data Source Management & Compliance</h2>
        <p className="mt-1 text-xs text-slate-400">
          All API credentials remain strictly on the backend. Unconfigured feeds never simulate live connectivity.
        </p>
        {health && (
          <div className="mt-3 grid grid-cols-2 gap-3 text-xs sm:grid-cols-4">
            <div className="rounded bg-terminal-card p-2.5 border border-slate-800">
              <div className="text-[10px] text-slate-500">Backend Version</div>
              <div className="font-mono font-semibold text-white">v{health.version}</div>
            </div>
            <div className="rounded bg-terminal-card p-2.5 border border-slate-800">
              <div className="text-[10px] text-slate-500">Environment</div>
              <div className="font-mono font-semibold text-white">{health.environment}</div>
            </div>
            <div className="rounded bg-terminal-card p-2.5 border border-slate-800">
              <div className="text-[10px] text-slate-500">Live Order Execution</div>
              <div className="font-mono font-semibold text-emerald-400">
                {health.live_order_execution_enabled ? "ENABLED" : "DISABLED (SAFE)"}
              </div>
            </div>
            <div className="rounded bg-terminal-card p-2.5 border border-slate-800 flex items-center justify-between gap-2">
              <div>
                <div className="text-[10px] text-slate-500">Demo Data Mode</div>
                <div className="font-mono font-semibold text-slate-200">
                  {health.demo_mode_active ? "ACTIVE (DEMO DATA)" : "OFF"}
                </div>
              </div>
              <button
                onClick={() => void onToggleDemoMode(!health.demo_mode_active)}
                className={`rounded border px-2 py-1 text-[10px] font-semibold ${
                  health.demo_mode_active
                    ? "border-purple-500/40 bg-purple-500/20 text-purple-200"
                    : "border-slate-700 bg-slate-800 text-slate-300 hover:text-white"
                }`}
              >
                {health.demo_mode_active ? "Turn OFF" : "Turn ON"}
              </button>
            </div>
          </div>
        )}
      </div>

      {/* Provider Adapter Cards */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        {sources.map((src) => (
          <div key={src.adapter_id} className="rounded-lg border border-terminal-border bg-terminal-card p-4">
            <div className="flex items-start justify-between gap-3">
              <div>
                <div className="flex items-center gap-2">
                  <h3 className="text-sm font-bold text-white">{src.provider_name}</h3>
                  <span className="rounded bg-slate-800 px-1.5 py-0.5 text-[10px] font-medium text-slate-300">
                    {src.category}
                  </span>
                </div>
                <div className="mt-1 flex flex-wrap items-center gap-2">
                  <DataStatusBadge status={src.data_status} delaySeconds={src.data_delay_seconds} />
                  <SessionBadge session={src.market_session} />
                  <span className="text-[11px] text-slate-400">
                    API: <strong className="text-slate-200">{src.api_health}</strong>
                  </span>
                </div>
              </div>

              <button
                onClick={() => handleToggle(src)}
                disabled={busyId === src.adapter_id}
                className={`rounded border px-3 py-1 text-xs font-semibold transition-colors ${
                  src.enabled
                    ? "border-emerald-500/40 bg-emerald-500/15 text-emerald-300 hover:bg-emerald-500/25"
                    : "border-slate-700 bg-slate-800 text-slate-400 hover:text-white"
                }`}
              >
                {src.enabled ? "ENABLED" : "DISABLED"}
              </button>
            </div>

            <div className="mt-3 grid grid-cols-3 gap-2 text-[11px]">
              <div className="rounded bg-slate-900/70 p-2">
                <span className="block text-slate-500">Connection</span>
                <span className="font-mono text-slate-200">{src.connection_status}</span>
              </div>
              <div className="rounded bg-slate-900/70 p-2">
                <span className="block text-slate-500">Last Update</span>
                <span className="font-mono text-slate-200">{formatTimestamp(src.last_successful_update)}</span>
              </div>
              <div className="rounded bg-slate-900/70 p-2">
                <span className="block text-slate-500">Rate Budget</span>
                <span className="font-mono text-slate-200">{src.rate_limit_remaining ?? "—"}</span>
              </div>
            </div>

            {src.configured && !src.error_status && (
              <div className="mt-3 flex items-center gap-1.5 text-xs text-emerald-400">
                <CheckCircle2 className="h-3.5 w-3.5" /> Credentials configured on backend.
              </div>
            )}

            {src.missing_requirements.length > 0 && (
              <div className="mt-3 rounded border border-amber-500/25 bg-amber-500/10 p-2.5 text-[11px] text-amber-200">
                <div className="flex items-center gap-1.5 font-semibold">
                  <KeyRound className="h-3.5 w-3.5 text-amber-400" /> Missing Backend Requirement:
                </div>
                <ul className="mt-1 list-disc pl-4 text-amber-100/90">
                  {src.missing_requirements.map((req) => (
                    <li key={req}>{req}</li>
                  ))}
                </ul>
              </div>
            )}

            {src.error_status && (
              <div className="mt-3 flex items-start gap-1.5 rounded border border-rose-500/25 bg-rose-500/10 p-2.5 text-[11px] text-rose-300">
                <ServerCrash className="mt-0.5 h-3.5 w-3.5 shrink-0" />
                <span>{src.error_status}</span>
              </div>
            )}
          </div>
        ))}
      </div>
    </div>
  );
};
