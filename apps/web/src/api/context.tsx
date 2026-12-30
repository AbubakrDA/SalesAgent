import { createContext, useContext, type ReactNode } from "react";
import type { SalesAgentApi } from "./types";

const ApiContext = createContext<SalesAgentApi | null>(null);

export function ApiProvider({ api, children }: { api: SalesAgentApi; children: ReactNode }) {
  return <ApiContext.Provider value={api}>{children}</ApiContext.Provider>;
}

export function useApi(): SalesAgentApi {
  const api = useContext(ApiContext);
  if (!api) throw new Error("useApi must be used inside ApiProvider");
  return api;
}
