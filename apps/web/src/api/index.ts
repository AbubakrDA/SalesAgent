import { createHttpApi } from "./http";
import { createMockApi } from "./mock";
import type { SalesAgentApi } from "./types";

export type { SalesAgentApi } from "./types";

export function createApi(mode: "mock" | "http"): SalesAgentApi {
  return mode === "http" ? createHttpApi() : createMockApi();
}
