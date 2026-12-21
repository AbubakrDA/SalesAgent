# SalesAgent

Multi-tenant, multi-agent AI sales platform for e-commerce stores (Arabic Egyptian dialect + English first). Supports web chat, WhatsApp, Instagram, and Messenger channels.

## Project Structure

```
sales-agent/
  AGENTS.md  README.md
  docs/ { architecture.md, adr/, superpowers/specs/, superpowers/plans/ }
  apps/
    api/
      src/salesagent/
        core/ (config, logging, db, tenancy, errors, tracing, state, router)
        gateway/ (web, whatsapp, instagram, messenger, message model)
        orchestration/ (state.py, router interface, hop/timeout/fallback)
        agents/ router|sales|support|order|handoff
        agents/workers/ { campaign, insights, qa_grader, catalog_enrichment }
        validators/ (grounding.py, safety.py)
        rag/ (ingest, chunking, embeddings, retriever)
        catalog/ (adapters/{mock,shopify,woocommerce}.py, sync.py)
        analytics/ (events, funnel, attribution)
        api/ (routers: chat, webhooks, admin, analytics)
      tests/ { unit, contract, integration, e2e }
    widget/ (TypeScript embeddable chat, RTL, product cards)
    admin/ (Next.js or Streamlit first)
  evals/ { datasets/{golden_ar_en,router_golden}.jsonl, run_evals.py, judges/ }
  infra/ { docker-compose.yml, Dockerfiles, migrations/ }
  .github/workflows/ci.yml (lint, types, tests, eval gate)
```

## M0 Foundations (Current)

- Project scaffold with uv
- CI pipeline: ruff check, mypy --strict, pytest
- Docker Compose: PostgreSQL + pgvector, Redis
- Alembic migrations with tenant_id enforcement
- Core modules: config, logging, tracing, tenancy, state, router
- FastAPI /health endpoint
- Contract tests for ConversationState, tenant isolation, AgentRouter

## Deployment Modes

The application supports three deployment modes, configured via `DEPLOY_MODE` environment variable
(default: `local`).

### `local`
- Uses SQLite (via `aiosqlite`) as the database
- In-process cache and queue
- SQLite FTS5 for vector search with app-layer tenant filter
- Run: `powershell -c "uv run uvicorn salesagent.main:app --host 0.0.0.0 --port 8000"`

### `docker`
- Uses PostgreSQL + Redis from `infra/docker-compose.yml`
- `pgvector` extension for vector search
- Postgres row-level security via `SET app.tenant_id`
- Run: `docker compose up -d`
- Requires: `uv run pytest -q -m requires_postgres` to run postgres-dependent tests

### `cloud`
- Uses managed Postgres/Redis via environment variables
- Secrets only from environment or secret manager
- Production-grade logging enabled
- `DEPLOY_MODE=cloud` refuses to start if required secrets are missing
- Run: `uv run salesagent-start` (production entrypoint)

Set `DEPLOY_MODE` in `.env`:
```powershell
$env:DEPLOY_MODE = "docker"
# or
$env:DEPLOY_MODE = "cloud"
```

## Getting Started

```bash
# Install uv
powershell -c "irm https://astral.sh/uv/install.ps1 | iex"

# Initialize project (already done)
uv init .

# Install dependencies
uv add fastapi sqlalchemy alembic psycopg2-binary redis pydantic-settings python-dotenv opentelemetry-api opentelemetry-sdk opentelemetry-exporter-otlp
uv add --dev ruff mypy pytest pytest-asyncio

# Start infrastructure
docker compose up -d

# Run migrations
alembic upgrade head

# Run the API
uv run uvicorn apps.api.src.salesagent.main:app --reload

# Run tests
uv run pytest

# Run CI checks
uv run ruff check
uv run mypy --strict
uv run pytest
```

## Health Check

```bash
curl http://localhost:8000/health
```

## Environment

Copy `.env.example` to `.env` and fill in values. Never commit `.env`.
