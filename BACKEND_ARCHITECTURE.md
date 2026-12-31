# SalesAgent Backend Architecture

## 1. Overview
The backend is a FastAPI application (`apps/api/src/salesagent`) built on SQLAlchemy async + SQLite (local) / PostgreSQL (docker/cloud). All data access is tenant-scoped via a per-request tenant context derived from a signature-verified JWT. The React frontend and widget talk to the backend via a shared camelCase JSON contract (`packages/api-types`).

## 2. Layering
```
main.py (FastAPI app, middleware, lifespan, router wiring)
  └─ api/
      ├─ deps.py         get_db (session), tenant_context (JWT → tenant context)
      ├─ schemas.py      Pydantic response models (camelCase fields)
      ├─ serializers.py  ORM models → API response models
      └─ routers/        auth, conversations, channels, analytics, health
  └─ core/
      ├─ config.py               pydantic-settings Settings (deploy_mode, DB URL, JWT)
      ├─ db.py                   async engine, session maker, init_db
      ├─ models.py               ORM models (User, Conversation, ChatMessage, Product, ...)
      ├─ tenancy.py              contextvar tenant context + Base.tenant_id mixin
      ├─ tenant_isolation.py     SQLAlchemy listeners + run_raw() guard
      ├─ security.py             PBKDF2 password hashing + HS256 JWT creation
      └─ seed.py                 default channel settings seeding
```

## 3. Request Flow
1. Client sends `Authorization: Bearer <JWT>`.
2. `tenant_context` dependency verifies the HS256 signature with `SECRET_KEY`, requires `exp`, parses `tenant_id` (UUID), and sets the tenant contextvar. Missing/invalid → 403; the handler never touches the DB.
3. `get_db` yields an `AsyncSession` that closes after the request.
4. ORM queries are automatically filtered by `tenant_id` via the `do_orm_execute` listener; inserts get `tenant_id` stamped in `before_flush`.
5. The router returns a Pydantic schema; FastAPI serializes it to camelCase JSON.
6. `finally` clears the tenant context (fail-safe).

## 4. Tenant Isolation
- Every table inherits `tenant_id` from `Base` (`tenancy.py`, non-null, indexed).
- READ: `with_loader_criteria(Base, cls.tenant_id == tenant)` is applied to every ORM SELECT/UPDATE/DELETE.
- WRITE: `before_flush` stamps `tenant_id` on new rows and raises `TenantViolation` for cross-tenant insert/modify/delete.
- No tenant context → `TenantContextMissing` (fail closed).
- Raw SQL is only allowed via `run_raw(session, sql, params)`, which requires a `:tenant_id` placeholder, rejects a caller-supplied `tenant_id`, and rejects multi-statement SQL.
- Login is the one tenant-unscoped query (`execution_options(tenant_unscoped=True)`) because email is globally unique; everything after login is scoped by the token's `tenant_id`.

## 5. Data Model
| Table | Purpose |
|---|---|
| `users` | Backend users; email (unique), password_hash, is_active, display_name |
| `channel_settings` | Per-tenant enablement for web/whatsapp/instagram/messenger/email (unique per tenant+channel) |
| `conversations` | Customer conversation: channel, customer_name, status (ai/handoff/closed) |
| `chat_messages` | Messages: role (customer/agent/human), text, created_at |
| `products` | Catalog: price_cents, compare_at_price_cents, currency, image_url, checkout_url, external_id, is_active |
| `product_variants` | Variant labels per product |
| `message_products` | Junction: products attached to a message (shown to customer) |
| `funnel_events` | Analytics events: event_type, payload JSON (e.g. `revenue_cents`) |

Money is stored as integer minor units (piasters/cents) and converted to major units only at the API boundary (`serializers.py`).

## 6. Deployment Modes
`DEPLOY_MODE` env var:
- `local` (default): SQLite via aiosqlite (`sqlite+aiosqlite:///.salesagent.db`), in-process.
- `docker`: Postgres + Redis via docker-compose, pgvector, Postgres RLS (`SET app.tenant_id`).
- `cloud`: managed Postgres/Redis via env vars; refuses SQLite and missing required secrets.

## 7. Database Initialization
- `main.py` lifespan calls `init_db()` on startup:
  1. Imports `core.models` so all tables register on `Base.metadata`.
  2. `Base.metadata.create_all` (idempotent).
  3. Seeds default channel settings for the default tenant via `seed_channel_settings(session)`.
- Tests use an in-memory SQLite engine (`StaticPool`) and override `get_db`.

## 8. Security
- Passwords: PBKDF2-HMAC-SHA256, 200k iterations, per-user random salt, constant-time compare (`security.py`).
- Tokens: HS256 JWT with `sub` (user id), `tenant_id`, `iat`, `exp` (`access_token_expire_minutes`, default 30).
- Verification rejects missing/malformed/forged/expired/alg=none tokens.
- No secrets in code: `.env.example` only; `SECRET_KEY` must be overridden in production.

## 9. Testing
- `apps/api/tests/` — unit, contract, integration, e2e.
- `apps/api/tests/contract/test_api_integration.py` — 10 tests covering auth, conversations, channels, funnel, and tenant isolation.
- Run: `pytest apps/api/tests` (109 tests). Lint: `ruff check apps/api`.
