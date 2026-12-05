import { useCallback, useEffect, useState } from "react";
import { InstrumentDetailDrawer } from "./components/InstrumentDetailDrawer";
import { Layout } from "./components/Layout";
import { apiClient, createMarketWebSocketUrl } from "./services/api";
import type {
  DashboardSnapshot,
  HealthResponse,
  MarketDirectionReport,
  NavTabId,
  NormalizedQuote,
} from "./types/market";
import { BacktestingView } from "./views/BacktestingView";
import { BseView } from "./views/BseView";
import { ChartsView } from "./views/ChartsView";
import { DashboardView } from "./views/DashboardView";
import { GiftNiftyView } from "./views/GiftNiftyView";
import { GlobalMarketsView } from "./views/GlobalMarketsView";
import { MarketAnalysisView } from "./views/MarketAnalysisView";
import { NseView } from "./views/NseView";
import { PaperTradingView } from "./views/PaperTradingView";
import { RiskManagementView } from "./views/RiskManagementView";
import { SettingsSourcesView } from "./views/SettingsSourcesView";
import { StockScannerView } from "./views/StockScannerView";
import { TradeJournalView } from "./views/TradeJournalView";
import { TradingSignalsView } from "./views/TradingSignalsView";
import { WatchlistView } from "./views/WatchlistView";

export function App() {
  const [activeTab, setActiveTab] = useState<NavTabId>("dashboard");
  const [chartSymbol, setChartSymbol] = useState<string>("NIFTY 50");
  const [snapshot, setSnapshot] = useState<DashboardSnapshot | null>(null);
  const [directionReport, setDirectionReport] = useState<MarketDirectionReport | null>(null);
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [refreshing, setRefreshing] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);
  const [wsConnected, setWsConnected] = useState<boolean>(false);
  const [selectedQuote, setSelectedQuote] = useState<NormalizedQuote | null>(null);

  const loadSnapshot = useCallback(async (isManual = false) => {
    if (isManual) setRefreshing(true);
    try {
      const [dash, h, dir] = await Promise.all([
        apiClient.getDashboard(),
        apiClient.getHealth(),
        apiClient.evaluateDirection(),
      ]);
      setSnapshot(dash);
      setHealth(h);
      setDirectionReport(dir);
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to fetch market snapshot");
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  }, []);

  const nseSession = snapshot?.nse.indices[0]?.session_status ?? "UNKNOWN";

  useEffect(() => {
    void loadSnapshot();
  }, [loadSnapshot]);

  useEffect(() => {
    const intervalMs = nseSession === "CLOSED" ? 60000 : 30000;
    const timer = window.setInterval(() => {
      if (document.visibilityState !== "hidden") {
        void loadSnapshot();
      }
    }, intervalMs);
    return () => window.clearInterval(timer);
  }, [loadSnapshot, nseSession]);

  useEffect(() => {
    let ws: WebSocket | null = null;
    let reconnectTimer: number | null = null;
    let disposed = false;

    const connect = () => {
      if (disposed) return;
      try {
        ws = new WebSocket(createMarketWebSocketUrl());
        ws.onopen = () => setWsConnected(true);
        ws.onclose = () => {
          setWsConnected(false);
          if (!disposed) {
            reconnectTimer = window.setTimeout(connect, 5000);
          }
        };
        ws.onerror = () => setWsConnected(false);
        ws.onmessage = (evt) => {
          try {
            const msg = JSON.parse(evt.data);
            if (msg.type === "market_snapshot" && Array.isArray(msg.sources)) {
              setSnapshot((prev) =>
                prev
                  ? {
                      ...prev,
                      sources: msg.sources,
                      timestamp: msg.timestamp ?? prev.timestamp,
                    }
                  : prev
              );
            }
          } catch {
            // Ignore malformed WS frame
          }
        };
      } catch {
        setWsConnected(false);
      }
    };

    connect();
    return () => {
      disposed = true;
      if (reconnectTimer) window.clearTimeout(reconnectTimer);
      ws?.close();
    };
  }, []);

  const handleToggleSource = async (adapterId: string, enabled: boolean) => {
    await apiClient.toggleSource(adapterId, enabled);
    await loadSnapshot(true);
  };

  const handleToggleDemoMode = async (enabled: boolean) => {
    await apiClient.setDemoMode(enabled);
    await loadSnapshot(true);
  };

  const demoModeActive = Boolean(health?.demo_mode_active ?? health?.allow_demo_data);
  const publicFeedActive = Boolean(health?.enable_public_market_feed);

  const renderContent = () => {
    if (activeTab === "dashboard") {
      return (
        <DashboardView
          snapshot={snapshot}
          directionReport={directionReport}
          loading={loading}
          error={error}
          demoModeActive={demoModeActive}
          publicFeedActive={publicFeedActive}
          onToggleDemoMode={handleToggleDemoMode}
          onSelectQuote={setSelectedQuote}
          onNavigate={setActiveTab}
        />
      );
    }
    if (activeTab === "global-markets") {
      return <GlobalMarketsView data={snapshot?.global_markets ?? null} onSelectQuote={setSelectedQuote} />;
    }
    if (activeTab === "market-analysis") {
      return <MarketAnalysisView report={directionReport} onReportUpdated={setDirectionReport} />;
    }
    if (activeTab === "nse") {
      return <NseView data={snapshot?.nse ?? null} onSelectQuote={setSelectedQuote} />;
    }
    if (activeTab === "bse") {
      return <BseView data={snapshot?.bse ?? null} onSelectQuote={setSelectedQuote} />;
    }
    if (activeTab === "gift-nifty") {
      return <GiftNiftyView data={snapshot?.gift_nifty ?? null} />;
    }
    if (activeTab === "charts") {
      return (
        <ChartsView
          symbol={chartSymbol}
          onSymbolChange={setChartSymbol}
          demoModeActive={demoModeActive}
          onToggleDemoMode={handleToggleDemoMode}
        />
      );
    }
    if (activeTab === "stock-scanner") {
      return (
        <StockScannerView
          onOpenChart={(sym) => {
            setChartSymbol(sym);
            setActiveTab("charts");
          }}
        />
      );
    }
    if (activeTab === "trading-signals") {
      return (
        <TradingSignalsView
          onOpenChart={(sym) => {
            setChartSymbol(sym);
            setActiveTab("charts");
          }}
        />
      );
    }
    if (activeTab === "watchlist") {
      return (
        <WatchlistView
          onOpenChart={(sym) => {
            setChartSymbol(sym);
            setActiveTab("charts");
          }}
        />
      );
    }
    if (activeTab === "risk-management") {
      return <RiskManagementView />;
    }
    if (activeTab === "paper-trading") {
      return <PaperTradingView />;
    }
    if (activeTab === "trade-journal") {
      return <TradeJournalView />;
    }
    if (activeTab === "backtesting") {
      return <BacktestingView />;
    }
    if (activeTab === "settings") {
      return (
        <SettingsSourcesView
          sources={snapshot?.sources ?? []}
          health={health}
          onToggleSource={handleToggleSource}
          onToggleDemoMode={handleToggleDemoMode}
        />
      );
    }

    return null;
  };

  return (
    <Layout
      activeTab={activeTab}
      onSelectTab={setActiveTab}
      wsConnected={wsConnected}
      lastUpdated={snapshot?.timestamp ?? null}
      nseSession={nseSession}
      onRefresh={() => void loadSnapshot(true)}
      refreshing={refreshing}
      allowDemoData={demoModeActive}
    >
      {renderContent()}
      <InstrumentDetailDrawer
        quote={selectedQuote}
        onClose={() => setSelectedQuote(null)}
        onNavigate={(tab, symbol) => {
          if (symbol) setChartSymbol(symbol);
          setActiveTab(tab);
        }}
      />
    </Layout>
  );
}

export default App;
