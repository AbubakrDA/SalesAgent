# M1 Implementation Status

## Overview
M1 — Backend & API Completion: implemented database-backed backend services, API contracts, authentication flow, tenant isolation, and React frontend integration with real backend endpoints.

## Completed
✅ SQLAlchemy ORM models: User, ChannelSetting, Conversation, ChatMessage, Product, ProductVariant, MessageProduct, FunnelEvent (apps/api/src/salesagent/core/models.py)
✅ Multi-tenant API with JWT-verified tenant context dependency (apps/api/src/salesagent/api/deps.py)
✅ API routers:
- auth: POST /api/v1/auth/login
- conversations: GET /api/v1/conversations
- channels: GET /api/v1/channels, PUT /api/v1/channels/{channel}
- analytics: GET /api/v1/analytics/funnel
✅ Pydantic response schemas with camelCase JSON contract shared via packages/api-types
✅ Default channel settings seeding per tenant (apps/api/src/salesagent/core/seed.py)
✅ Per-request database session management (get_db dependency)
✅ Revenue funnel metrics computation (chats → saw products → clicked → orders → revenue)
✅ Raw SQL guard via `run_raw()` with `:tenant_id` binding (apps/api/src/salesagent/core/tenant_isolation.py)
✅ Full tenant isolation: ORM auto-filtering + insert stamping + violation errors

## Test Status
✅ 109 backend tests passing (99 original + 10 new integration tests: auth, conversations, channels, funnel, tenant isolation)
✅ ruff clean (0 errors); mypy clean on all changed files

## Known Gaps
- Frontend still defaults to mock mode: set `VITE_API_MODE=http` in `apps/web/.env.local` to enable real backend calls
- `npm audit` cannot run in this environment (PowerShell execution policy); run manually
- Infra/migrations/versions/0001_initial.py is a Postgres-only migration; not compatible with SQLite local mode (tables are created via `init_db`)

## Next
M2 — WebSocket chat, KB ingestion, hybrid retriever, cited answers, rule-based router, handoff, grounding validator (per docs/superpowers/plans/m1-web-chat-support-plan.md).