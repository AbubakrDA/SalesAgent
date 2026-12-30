import type { Channel, ChannelSetting, Conversation, FunnelStats } from "@salesagent/api-types";
import type { SalesAgentApi } from "./types";

/**
 * Real backend client. Endpoint paths are the contract the FastAPI side should implement
 * (adjust here when the OpenAPI schema is final). The tenant comes from the JWT on the server;
 * the client never sends a tenant id.
 */
export function createHttpApi(baseUrl = ""): SalesAgentApi {
  async function request<T>(path: string, token: string | null, init: RequestInit = {}): Promise<T> {
    const response = await fetch(`${baseUrl}${path}`, {
      ...init,
      headers: {
        "Content-Type": "application/json",
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
        ...init.headers,
      },
    });
    if (!response.ok) throw new Error(`Request failed: ${response.status}`);
    return (await response.json()) as T;
  }

  return {
    async login(email, password) {
      const data = await request<{ access_token: string }>("/api/v1/auth/login", null, {
        method: "POST",
        body: JSON.stringify({ email, password }),
      });
      return { token: data.access_token };
    },
    listConversations: (token) => request<Conversation[]>("/api/v1/conversations", token),
    listChannels: (token) => request<ChannelSetting[]>("/api/v1/channels", token),
    setChannel: (token, channel: Channel, enabled) =>
      request<ChannelSetting>(`/api/v1/channels/${channel}`, token, { method: "PUT", body: JSON.stringify({ enabled }) }),
    getFunnel: (token) => request<FunnelStats>("/api/v1/analytics/funnel", token),
  };
}
