import React, { useEffect, useRef } from "react";

interface TradingViewWidgetProps {
  mode: "single-quote" | "symbol-info" | "advanced-chart";
  symbol?: string;
  height?: number;
}

const SCRIPT_URLS: Record<TradingViewWidgetProps["mode"], string> = {
  "single-quote": "https://s3.tradingview.com/external-embedding/embed-widget-single-quote.js",
  "symbol-info": "https://s3.tradingview.com/external-embedding/embed-widget-symbol-info.js",
  "advanced-chart": "https://s3.tradingview.com/external-embedding/embed-widget-advanced-chart.js",
};

export const TradingViewWidget: React.FC<TradingViewWidgetProps> = ({
  mode,
  symbol = "NSEIX:NIFTY1!",
  height = 460,
}) => {
  const containerRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    const container = containerRef.current;
    if (!container) return;

    container.innerHTML = "";
    const widgetSlot = document.createElement("div");
    widgetSlot.className = "tradingview-widget-container__widget";
    container.appendChild(widgetSlot);

    const script = document.createElement("script");
    script.type = "text/javascript";
    script.async = true;
    script.src = SCRIPT_URLS[mode];

    const config =
      mode === "advanced-chart"
        ? {
            width: "100%",
            height,
            symbol,
            interval: "5",
            timezone: "Asia/Kolkata",
            theme: "dark",
            style: "1",
            locale: "en",
            allow_symbol_change: false,
            calendar: false,
            support_host: "https://www.tradingview.com",
          }
        : {
            symbol,
            width: "100%",
            colorTheme: "dark",
            isTransparent: true,
            locale: "en",
          };

    script.textContent = JSON.stringify(config);
    container.appendChild(script);

    return () => {
      container.innerHTML = "";
    };
  }, [mode, symbol, height]);

  return (
    <div
      ref={containerRef}
      className="tradingview-widget-container w-full overflow-hidden"
      style={
        mode === "advanced-chart"
          ? { height }
          : mode === "single-quote"
            ? { minHeight: 120 }
            : undefined
      }
    />
  );
};
