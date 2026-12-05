import React, { useState } from "react";
import {
  Activity,
  BarChart3,
  BookOpen,
  CandlestickChart,
  Compass,
  FlaskConical,
  Globe2,
  IndianRupee,
  LayoutDashboard,
  ListChecks,
  Menu,
  Radar,
  RefreshCw,
  Settings,
  ShieldAlert,
  Sparkles,
  TrendingUp,
  Wifi,
  WifiOff,
  X,
} from "lucide-react";
import type { NavTabId } from "../types/market";
import { formatIstTime } from "../utils/time";

export interface NavItem {
  id: NavTabId;
  label: string;
  icon: React.ComponentType<{ className?: string }>;
  phaseBadge?: string;
}

export const NAV_ITEMS: NavItem[] = [
  { id: "dashboard", label: "Dashboard", icon: LayoutDashboard },
  { id: "global-markets", label: "Global Markets", icon: Globe2 },
  { id: "market-analysis", label: "Market Analysis", icon: Compass },
  { id: "nse", label: "NSE", icon: TrendingUp },
  { id: "bse", label: "BSE", icon: IndianRupee },
  { id: "gift-nifty", label: "GIFT NIFTY", icon: Activity },
  { id: "stock-scanner", label: "Stock Scanner", icon: Radar },
  { id: "charts", label: "Charts", icon: CandlestickChart },
  { id: "trading-signals", label: "Trading Signals", icon: Sparkles },
  { id: "watchlist", label: "Watchlist", icon: ListChecks },
  { id: "risk-management", label: "Risk Management", icon: ShieldAlert },
  { id: "paper-trading", label: "Paper Trading", icon: BarChart3 },
  { id: "trade-journal", label: "Trade Journal", icon: BookOpen },
  { id: "backtesting", label: "Backtesting", icon: FlaskConical },
  { id: "settings", label: "Settings", icon: Settings },
];

interface LayoutProps {
  activeTab: NavTabId;
  onSelectTab: (tab: NavTabId) => void;
  wsConnected: boolean;
  lastUpdated: string | null;
  nseSession: string;
  onRefresh: () => void;
  refreshing: boolean;
  allowDemoData: boolean;
  children: React.ReactNode;
}

export const Layout: React.FC<LayoutProps> = ({
  activeTab,
  onSelectTab,
  wsConnected,
  lastUpdated,
  nseSession,
  onRefresh,
  refreshing,
  allowDemoData,
  children,
}) => {
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  const renderNav = () => (
    <nav className="flex-1 space-y-0.5 overflow-y-auto px-2.5 py-3">
      {NAV_ITEMS.map((item) => {
        const Icon = item.icon;
        const active = activeTab === item.id;
        return (
          <button
            key={item.id}
            onClick={() => {
              onSelectTab(item.id);
              setMobileMenuOpen(false);
            }}
            className={`flex w-full items-center justify-between rounded-md px-2.5 py-2 text-left text-xs font-medium transition-colors ${
              active
                ? "bg-emerald-500/15 text-emerald-400 border border-emerald-500/30"
                : "text-slate-400 hover:bg-slate-800/70 hover:text-slate-100 border border-transparent"
            }`}
          >
            <span className="flex items-center gap-2.5 truncate">
              <Icon className="h-4 w-4 shrink-0" />
              <span className="truncate">{item.label}</span>
            </span>
            {item.phaseBadge && (
              <span className="rounded bg-slate-800 px-1.5 py-0.5 text-[9px] font-semibold text-slate-400">
                {item.phaseBadge}
              </span>
            )}
          </button>
        );
      })}
    </nav>
  );

  return (
    <div className="flex h-screen w-full overflow-hidden bg-terminal-bg text-slate-100">
      {/* Desktop Sidebar */}
      <aside className="hidden w-56 shrink-0 flex-col border-r border-terminal-border bg-terminal-panel lg:flex">
        <div className="flex h-14 items-center gap-2.5 border-b border-terminal-border px-4">
          <div className="flex h-8 w-8 items-center justify-center rounded-md bg-emerald-500/15 border border-emerald-500/30 text-emerald-400 font-bold text-xs">
            IN
          </div>
          <div className="min-w-0">
            <div className="truncate text-xs font-bold tracking-wide text-white">INTRADAY INTEL</div>
            <div className="truncate text-[10px] text-slate-400">NSE + BSE + GLOBAL</div>
          </div>
        </div>
        {renderNav()}
        <div className="border-t border-terminal-border p-3 text-[10px] text-slate-500">
          <div>Paper Mode Active</div>
          <div className="mt-0.5 text-slate-400">Live Orders: DISABLED</div>
        </div>
      </aside>

      {/* Mobile Sidebar Overlay */}
      {mobileMenuOpen && (
        <div className="fixed inset-0 z-40 flex lg:hidden">
          <div className="fixed inset-0 bg-black/70" onClick={() => setMobileMenuOpen(false)} />
          <aside className="relative z-50 flex w-64 flex-col border-r border-terminal-border bg-terminal-panel">
            <div className="flex h-14 items-center justify-between border-b border-terminal-border px-4">
              <span className="text-xs font-bold text-white">INTRADAY INTEL</span>
              <button onClick={() => setMobileMenuOpen(false)} className="text-slate-400 hover:text-white">
                <X className="h-5 w-5" />
              </button>
            </div>
            {renderNav()}
          </aside>
        </div>
      )}

      {/* Main Content Shell */}
      <div className="flex min-w-0 flex-1 flex-col overflow-hidden">
        <header className="flex h-14 shrink-0 items-center justify-between border-b border-terminal-border bg-terminal-panel px-4">
          <div className="flex items-center gap-3">
            <button
              onClick={() => setMobileMenuOpen(true)}
              className="rounded p-1.5 text-slate-400 hover:bg-slate-800 hover:text-white lg:hidden"
              aria-label="Open navigation menu"
            >
              <Menu className="h-5 w-5" />
            </button>
            <div className="flex items-center gap-2">
              <span className="text-sm font-semibold text-white">
                {NAV_ITEMS.find((i) => i.id === activeTab)?.label ?? "Dashboard"}
              </span>
              <span className="hidden rounded border border-slate-700 bg-slate-800/80 px-2 py-0.5 text-[10px] font-medium text-slate-300 sm:inline-flex">
                NSE SESSION: {nseSession}
              </span>
              {allowDemoData && (
                <span className="rounded border border-purple-500/30 bg-purple-500/15 px-2 py-0.5 text-[10px] font-semibold text-purple-300">
                  DEMO MODE ENABLED
                </span>
              )}
            </div>
          </div>

          <div className="flex items-center gap-3">
            <div
              className={`hidden items-center gap-1.5 rounded border px-2 py-1 text-[10px] font-medium sm:flex ${
                wsConnected
                  ? "border-emerald-500/30 bg-emerald-500/10 text-emerald-400"
                  : "border-amber-500/30 bg-amber-500/10 text-amber-300"
              }`}
            >
              {wsConnected ? <Wifi className="h-3 w-3" /> : <WifiOff className="h-3 w-3" />}
              {wsConnected ? "WS STREAM" : "REST POLLING"}
            </div>
            {lastUpdated && (
              <span className="hidden font-mono text-[11px] text-slate-400 md:inline">
                Sync: {formatIstTime(lastUpdated, true)}
              </span>
            )}
            <button
              onClick={onRefresh}
              disabled={refreshing}
              className="inline-flex items-center gap-1.5 rounded border border-terminal-border bg-terminal-card px-2.5 py-1.5 text-xs font-medium text-slate-200 hover:bg-slate-800 disabled:opacity-50"
            >
              <RefreshCw className={`h-3.5 w-3.5 ${refreshing ? "animate-spin" : ""}`} />
              <span className="hidden sm:inline">Refresh</span>
            </button>
          </div>
        </header>

        <main className="flex-1 overflow-y-auto p-4 md:p-5">{children}</main>
      </div>
    </div>
  );
};
