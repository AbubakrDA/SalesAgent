import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import type { ChatMessage } from "@salesagent/api-types";
import { init } from "./embed";
import { Widget } from "./Widget";
import { createMockTransport, type ChatTransport } from "./transport";

async function openAndSend(text: string) {
  const user = userEvent.setup();
  await user.click(screen.getByRole("button", { name: /open chat|افتح المحادثة/i }));
  await user.type(screen.getByRole("textbox"), text);
  await user.click(screen.getByRole("button", { name: /send|إرسال/i }));
  return user;
}

function transportReplying(reply: ChatMessage): ChatTransport {
  return { send: async () => [reply] };
}

const base = { id: "a", role: "agent" as const, createdAt: "2026-12-30T00:00:00Z" };

describe("Widget", () => {
  it("opens, sends a message and shows the agent reply with a product card", async () => {
    render(<Widget transport={createMockTransport()} lang="en" />);
    await openAndSend("hair loss");
    expect(await screen.findByText("Here is a good place to start:")).toBeInTheDocument();
    const card = screen.getByRole("article", { name: "Hair Serum" });
    expect(card).toHaveTextContent("550");
    expect(card).toHaveTextContent("650");
    expect(within(card).getByRole("link", { name: "Buy Now" })).toHaveAttribute("href", "https://shop.example.com/checkout/p1");
  });

  it("renders HTML in messages as text, never as elements", async () => {
    const payload = '<img src=x onerror="alert(1)">';
    render(<Widget transport={transportReplying({ ...base, text: payload })} lang="en" />);
    await openAndSend(payload);
    expect((await screen.findAllByText(payload)).length).toBe(2);
    expect(document.querySelector("img")).toBeNull();
  });

  it("does not render a Buy Now link for javascript: checkout URLs", async () => {
    const reply: ChatMessage = {
      ...base,
      text: "Look",
      products: [{ id: "p", name: "Bad", price: 1, currency: "EGP", checkoutUrl: "javascript:alert(1)" }],
    };
    render(<Widget transport={transportReplying(reply)} lang="en" />);
    await openAndSend("hi");
    const card = await screen.findByRole("article", { name: "Bad" });
    expect(within(card).queryByRole("link")).toBeNull();
  });

  it("uses rtl direction and Arabic labels for ar", async () => {
    const { container } = render(<Widget transport={createMockTransport()} lang="ar" />);
    expect(container.querySelector(".sa-root")).toHaveAttribute("dir", "rtl");
    expect(screen.getByRole("button", { name: "افتح المحادثة" })).toBeInTheDocument();
  });

  it("shows an error message when the transport fails", async () => {
    render(<Widget transport={{ send: async () => { throw new Error("down"); } }} lang="en" />);
    await openAndSend("hi");
    expect(await screen.findByRole("alert")).toBeInTheDocument();
  });
});

describe("init (embedding)", () => {
  it("mounts inside a shadow root with its own styles and can be destroyed", () => {
    const { destroy } = init({ mock: true });
    const host = document.querySelector("[data-sales-agent-widget]");
    expect(host).not.toBeNull();
    expect(host?.shadowRoot).not.toBeNull();
    expect(host?.shadowRoot?.querySelector("style")?.textContent).toContain(".sa-root");
    destroy();
    expect(document.querySelector("[data-sales-agent-widget]")).toBeNull();
  });

  it("refuses to start without a transport", () => {
    expect(() => init()).toThrow(/transport/);
  });
});
