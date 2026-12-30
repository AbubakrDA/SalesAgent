# SalesAgent frontend (React + Vite + TypeScript)

- `apps/web`    admin dashboard: login, inbox, channels, revenue funnel. Arabic (RTL) / English.
- `apps/widget` embeddable chat widget: one IIFE file, Shadow DOM, product cards with Buy Now.
- `packages/api-types` shared types and `isSafeHttpUrl`.

## Run (Windows PowerShell)
    npm install
    npm run dev:web        # http://localhost:5173, mock API by default
    npm run dev:widget     # demo page with the widget
    npm test
    npm run typecheck
    npm run build          # apps/widget/dist/sales-agent-widget.js

## Embed on a store
    <script src="https://YOUR-CDN/sales-agent-widget.js"></script>
    <script>SalesAgentWidget.init({ lang: "ar", transport: yourTransport })</script>
`mock: true` is for demos only. In production pass a transport backed by the FastAPI WebSocket.

## Switch to the real backend
Copy `apps/web/.env.example` to `.env.local` and set `VITE_API_MODE=http`.
The dev server proxies `/api` and `/ws` to localhost:8000. The http client in `apps/web/src/api/http.ts`
expects: POST /api/v1/auth/login, GET /api/v1/conversations, GET and PUT /api/v1/channels, GET /api/v1/funnel.
Adjust it to the real FastAPI contract (generate types from /openapi.json later).

## Rules enforced by tests
Prices, links and stock are shown exactly as the API returns them. Message text is rendered as text only.
Checkout links must be http(s). The admin token lives in memory only, never localStorage.
