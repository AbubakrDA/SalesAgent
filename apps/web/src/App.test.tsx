import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import type { Conversation } from "@salesagent/api-types";
import App from "./App";
import { ApiProvider } from "./api/context";
import { createMockApi } from "./api/mock";
import type { SalesAgentApi } from "./api/types";
import { AuthProvider } from "./auth";
import { LangProvider } from "./i18n";

function renderApp(opts: { api?: SalesAgentApi; route?: string; lang?: "ar" | "en" } = {}) {
  const api = opts.api ?? createMockApi();
  render(
    <LangProvider initial={opts.lang ?? "en"}>
      <ApiProvider api={api}>
        <AuthProvider>
          <MemoryRouter initialEntries={[opts.route ?? "/inbox"]}>
            <App />
          </MemoryRouter>
        </AuthProvider>
      </ApiProvider>
    </LangProvider>,
  );
  return api;
}

async function signIn() {
  const user = userEvent.setup();
  await user.type(screen.getByLabelText(/email/i), "owner@example.com");
  await user.type(screen.getByLabelText(/password/i), "secret");
  await user.click(screen.getByRole("button", { name: /sign in/i }));
  return user;
}

describe("auth", () => {
  it("redirects to /login without a token", () => {
    renderApp({ route: "/inbox" });
    expect(screen.getByRole("button", { name: /sign in/i })).toBeInTheDocument();
  });

  it("signs in and shows the inbox", async () => {
    renderApp({ route: "/login" });
    await signIn();
    expect(await screen.findByText("Omar Hassan")).toBeInTheDocument();
  });

  it("shows an error for empty credentials", async () => {
    renderApp({ route: "/login" });
    const user = userEvent.setup();
    await user.click(screen.getByRole("button", { name: /sign in/i }));
    expect(await screen.findByRole("alert")).toBeInTheDocument();
  });
});

describe("language and direction", () => {
  it("sets html dir to rtl for Arabic and ltr for English", async () => {
    renderApp({ route: "/login", lang: "ar" });
    expect(document.documentElement.dir).toBe("rtl");
    expect(document.documentElement.lang).toBe("ar");
    const user = userEvent.setup();
    await user.click(screen.getByRole("button", { name: "English" }));
    expect(document.documentElement.dir).toBe("ltr");
  });
});

describe("inbox safety", () => {
  function apiWith(conversations: Conversation[]): SalesAgentApi {
    return { ...createMockApi(), listConversations: async () => conversations };
  }

  it("renders HTML in customer messages as text, never as elements", async () => {
    const payload = '<img src=x onerror="alert(1)">';
    const api = apiWith([
      {
        id: "x",
        channel: "web",
        customerName: "Mallory",
        status: "ai",
        lastMessageAt: "2026-12-30T00:00:00Z",
        messages: [{ id: "m", role: "customer", text: payload, createdAt: "2026-12-30T00:00:00Z" }],
      },
    ]);
    renderApp({ api, route: "/login" });
    const user = await signIn();
    await user.click(await screen.findByRole("button", { name: /Mallory/ }));
    expect(await screen.findByText(payload)).toBeInTheDocument();
    expect(document.querySelector("img")).toBeNull();
  });

  it("does not render a Buy Now link for javascript: URLs and keeps rel on https links", async () => {
    const product = (id: string, url: string) => ({ id, name: `P-${id}`, price: 10, currency: "EGP", checkoutUrl: url });
    const api = apiWith([
      {
        id: "x",
        channel: "web",
        customerName: "Buyer",
        status: "ai",
        lastMessageAt: "2026-12-30T00:00:00Z",
        messages: [
          {
            id: "m",
            role: "agent",
            text: "Try these",
            createdAt: "2026-12-30T00:00:00Z",
            products: [product("bad", "javascript:alert(1)"), product("good", "https://shop.example.com/c")],
          },
        ],
      },
    ]);
    renderApp({ api, route: "/login" });
    const user = await signIn();
    await user.click(await screen.findByRole("button", { name: /Buyer/ }));
    const bad = await screen.findByRole("article", { name: "P-bad" });
    expect(within(bad).queryByRole("link")).toBeNull();
    const good = screen.getByRole("article", { name: "P-good" });
    const link = within(good).getByRole("link", { name: /buy now/i });
    expect(link).toHaveAttribute("href", "https://shop.example.com/c");
    expect(link).toHaveAttribute("rel", "noopener noreferrer");
  });

  it("shows product prices exactly as returned by the API", async () => {
    renderApp({ route: "/login", lang: "en" });
    const user = await signIn();
    await user.click(await screen.findByRole("button", { name: /منى أحمد/ }));
    const card = await screen.findByRole("article", { name: "Hair Serum" });
    expect(card).toHaveTextContent("550");
    expect(card).toHaveTextContent("650");
  });
});

describe("channels and funnel", () => {
  it("toggles a channel through the API and updates the switch", async () => {
    const api = createMockApi();
    const spy = vi.spyOn(api, "setChannel");
    renderApp({ api, route: "/login" });
    const user = await signIn();
    await user.click(await screen.findByRole("link", { name: /channels/i }));
    const messenger = await screen.findByRole("switch", { name: "Messenger" });
    expect(messenger).toHaveAttribute("aria-checked", "false");
    await user.click(messenger);
    await waitFor(() => expect(messenger).toHaveAttribute("aria-checked", "true"));
    expect(spy).toHaveBeenCalledWith("mock-token", "messenger", true);
  });

  it("shows funnel values exactly as returned", async () => {
    renderApp({ route: "/login" });
    const user = await signIn();
    await user.click(await screen.findByRole("link", { name: /revenue funnel/i }));
    expect(await screen.findByText("1,098")).toBeInTheDocument();
    expect(screen.getByText("124")).toBeInTheDocument();
  });
});
