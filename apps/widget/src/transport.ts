import type { ChatMessage } from "@salesagent/api-types";

/** The seam to the backend. A WebSocket/HTTP transport implements this later; the UI does not change. */
export interface ChatTransport {
  send(text: string): Promise<ChatMessage[]>;
}

let counter = 0;
const id = () => `m${++counter}`;

/** Demo transport used for development and tests. */
export function createMockTransport(): ChatTransport {
  return {
    async send(text) {
      const wantsHair = /hair|شعر/i.test(text);
      const reply: ChatMessage = {
        id: id(),
        role: "agent",
        text: wantsHair ? "Here is a good place to start:" : "Thanks! A teammate or I will help you shortly.",
        createdAt: new Date().toISOString(),
        products: wantsHair
          ? [
              {
                id: "p1",
                name: "Hair Serum",
                price: 550,
                compareAtPrice: 650,
                currency: "EGP",
                variants: [{ id: "v1", label: "60 ml" }, { id: "v2", label: "120 ml" }],
                checkoutUrl: "https://shop.example.com/checkout/p1",
              },
            ]
          : undefined,
      };
      return [reply];
    },
  };
}
