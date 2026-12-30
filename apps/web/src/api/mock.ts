import type { Channel, ChannelSetting, Conversation, FunnelStats } from "@salesagent/api-types";
import type { SalesAgentApi } from "./types";

export function createMockApi(): SalesAgentApi {
  const channels: ChannelSetting[] = [
    { channel: "web", enabled: true },
    { channel: "whatsapp", enabled: true },
    { channel: "instagram", enabled: true },
    { channel: "messenger", enabled: false },
    { channel: "email", enabled: false },
  ];
  const conversations: Conversation[] = [
    {
      id: "c1",
      channel: "whatsapp",
      customerName: "منى أحمد",
      status: "ai",
      lastMessageAt: "2026-12-30T08:10:00Z",
      messages: [
        { id: "m1", role: "customer", text: "عندي تساقط شعر، تنصحيني بإيه؟", createdAt: "2026-12-30T08:09:00Z" },
        {
          id: "m2",
          role: "agent",
          text: "أنسب بداية: سيروم للجذور مع دعم غذائي.",
          createdAt: "2026-12-30T08:10:00Z",
          products: [
            {
              id: "p1",
              name: "Hair Serum",
              price: 550,
              compareAtPrice: 650,
              currency: "EGP",
              checkoutUrl: "https://shop.example.com/checkout/p1",
            },
          ],
        },
      ],
    },
    {
      id: "c2",
      channel: "web",
      customerName: "Omar Hassan",
      status: "handoff",
      lastMessageAt: "2026-12-30T07:40:00Z",
      messages: [
        { id: "m3", role: "customer", text: "My order has not arrived and I want a refund", createdAt: "2026-12-30T07:39:00Z" },
        { id: "m4", role: "agent", text: "I am passing this to a teammate who can check your order.", createdAt: "2026-12-30T07:40:00Z" },
      ],
    },
    {
      id: "c3",
      channel: "instagram",
      customerName: "Sara Ali",
      status: "closed",
      lastMessageAt: "2026-12-29T18:00:00Z",
      messages: [{ id: "m5", role: "customer", text: "Shipping time to Alexandria?", createdAt: "2026-12-29T17:59:00Z" }],
    },
  ];
  const funnel: FunnelStats = { chats: 1098, sawProducts: 860, clickedProduct: 291, orders: 124, revenue: 113395, currency: "EGP" };

  return {
    async login(email, password) {
      if (!email.trim() || !password) throw new Error("invalid credentials");
      return { token: "mock-token" };
    },
    async listConversations() {
      return structuredClone(conversations);
    },
    async listChannels() {
      return structuredClone(channels);
    },
    async setChannel(_token, channel: Channel, enabled) {
      const item = channels.find((c) => c.channel === channel);
      if (!item) throw new Error("unknown channel");
      item.enabled = enabled;
      return { ...item };
    },
    async getFunnel() {
      return { ...funnel };
    },
  };
}
