# M0 Foundations Plan

## Objective
Scaffold the project, set up CI, Docker Compose, migrations, tenancy, tracing, ConversationState contract, and AgentRouter interface. Get `docker compose up` working, health checks passing, and CI green.

## Milestone: M0

### Tasks (ordered, red tests first)

1. **Project scaffold**
   - File: `sales-agent/AGENTS.md` - already created
   - File: `sales-agent/README.md`
   - File: `sales-agent/docs/architecture.md`
   - File: `sales-agent/docs/adr/`
   - File: `sales-agent/infra/docker-compose.yml`
   - File: `sales-agent/infra/Dockerfiles/`
   - Command: `uv init .` or `python -m venv .venv`
   
2. **CI pipeline**
   - File: `.github/workflows/ci.yml`
   - Lint: `ruff check`
   - Types: `mypc --strict`
   - Tests: `pytest`
   - Eval gate: run evals, report metrics
   
3. **Database & migrations**
   - File: `infra/migrations/`
   - Setup: PostgreSQL + pgvector via Docker Compose
   - Migration: initial schema (tenants, conversations, events, catalog)
   - Command: `alembic init`
   
4. **Tenancy layer**
   - File: `apps/api/src/salesagent/core/tenancy.py`
   - Middleware: inject `tenant_id` from JWT or subdomain
   - Enforce `tenant_id` on every DB row (SQLAlchemy declarative base mixin)
   - Test: tenant isolation query returns correct rows only
   
5. **Tracing & observability**
   - File: `apps/api/src/salesagent/core/tracing.py`
   - OpenTelemetry setup with Langfuse or equivalent
   - One parent trace across agents
   - Grounding validator audit log span
   
6. **ConversationState contract**
   - File: `apps/api/src/salesagent/core/state.py`
   - Pydantic model shared between all agents
   - Typed fields only, no free-text relays
   - Fields: `tenant_id`, `channel`, `message_id`, `context`, `agent_state`, `metadata`
   - Contract tests: serialize/deserialize roundtrip, tenant isolation
   
7. **AgentRouter interface**
   - File: `apps/api/src/salesagent/core/router.py`
   - Protocol: `route(message) -> AgentType`
   - Rule-based first (pattern matching, intent detection)
   - LLM supervisor hook point for M2
   - Test: routes web chat to sales, support queries to support
   
8. **Contract tests for M0**
   - File: `api/tests/contract/test_conversation_state.py`
   - File: `api/tests/contract/test_tenant_isolation.py`
   - File: `api/tests/contract/test_agent_router.py`
   - All must pass before any app code

## Acceptance Criteria (M0 Done)
- [`docker compose up`](http://docker compose up) works, all services healthy
- CI: `ruff check` green, `mypy --strict` green, `pytest` green
- Tenant isolation: `tenant_id` enforced, cross-tenant queries return empty
- ConversationState: Pydantic model, roundtrip serializable, no free-text fields
- AgentRouter: routes correctly based on rules, LLM supervisor hook exists

## Risks
- Tenant_id leakage across queries (mitigate: enforce mixin at DB layer, test every query)
- ConversationState bloat (mitigate: keep minimal fields, typed Pydantic only)
- Router rules too narrow (mitigate: design extension point for LLM supervisor)

## Parallel Worktrees (M0)
- `worktree: architect` - scaffold, CI, Docker, DB schema (agent: default)
- `worktree: test-writer` - contract tests for ConversationState, tenant isolation, router (agent: default)
- These worktrees MUST NOT touch same files; coordinate via contract interfaces