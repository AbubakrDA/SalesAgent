import type { Channel, ChannelSetting, Conversation, FunnelStats } from "@salesagent/api-types";

/** The only surface the UI uses to talk to the backend. Swap implementations via VITE_API_MODE. */
export interface SalesAgentApi {
  login(email: string, password: string): Promise<{ token: string }>;
  listConversations(token: string): Promise<Conversation[]>;
  listChannels(token: string): Promise<ChannelSetting[]>;
  setChannel(token: string, channel: Channel, enabled: boolean): Promise<ChannelSetting>;
  getFunnel(token: string): Promise<FunnelStats>;
}
