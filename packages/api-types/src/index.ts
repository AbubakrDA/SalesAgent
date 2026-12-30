/**
 * API contracts shared by the admin app and the widget.
 * Hand-written for now; replace with types generated from the FastAPI OpenAPI schema
 * (openapi-typescript) once the backend contract is stable.
 */
export type Language = "ar" | "en";
export type Channel = "web" | "whatsapp" | "instagram" | "messenger" | "email";

export interface ProductVariant {
  id: string;
  label: string;
}

/** Prices always come from the backend; the UI never computes or invents them. */
export interface Product {
  id: string;
  name: string;
  price: number;
  compareAtPrice?: number;
  currency: string;
  imageUrl?: string;
  variants?: ProductVariant[];
  checkoutUrl: string;
}

export interface ChatMessage {
  id: string;
  role: "customer" | "agent" | "human";
  text: string;
  products?: Product[];
  createdAt: string;
}

export interface Conversation {
  id: string;
  channel: Channel;
  customerName: string;
  status: "ai" | "handoff" | "closed";
  lastMessageAt: string;
  messages: ChatMessage[];
}

export interface ChannelSetting {
  channel: Channel;
  enabled: boolean;
}

export interface FunnelStats {
  chats: number;
  sawProducts: number;
  clickedProduct: number;
  orders: number;
  revenue: number;
  currency: string;
}

/** Only http(s) URLs may be used for links (blocks javascript:, data:, etc.). */
export function isSafeHttpUrl(value: string): boolean {
  try {
    const url = new URL(value);
    return url.protocol === "https:" || url.protocol === "http:";
  } catch {
    return false;
  }
}
