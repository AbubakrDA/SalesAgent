import { createRoot } from "react-dom/client";
import type { Language } from "@salesagent/api-types";
import css from "./widget.css?inline";
import { Widget } from "./Widget";
import { createMockTransport, type ChatTransport } from "./transport";

export interface InitOptions {
  lang?: Language;
  /** Backend transport. Until the real one exists, pass `mock: true` for the demo transport. */
  transport?: ChatTransport;
  mock?: boolean;
}

export function init(options: InitOptions = {}): { destroy: () => void } {
  const transport = options.transport ?? (options.mock ? createMockTransport() : null);
  if (!transport) throw new Error("SalesAgentWidget.init: provide a transport or set mock: true");

  const host = document.createElement("div");
  host.setAttribute("data-sales-agent-widget", "");
  // Shadow DOM isolates the widget's CSS from the store page (and the page's CSS from the widget).
  const shadow = host.attachShadow({ mode: "open" });
  const style = document.createElement("style");
  style.textContent = css;
  const mount = document.createElement("div");
  shadow.append(style, mount);
  document.body.append(host);

  const root = createRoot(mount);
  root.render(<Widget transport={transport} lang={options.lang ?? "en"} />);
  return {
    destroy() {
      root.unmount();
      host.remove();
    },
  };
}

declare global {
  interface Window {
    SalesAgentWidget?: { init: typeof init };
  }
}
if (typeof window !== "undefined") window.SalesAgentWidget = { init };
