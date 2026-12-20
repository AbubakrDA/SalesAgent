# AGENTS.md - SalesAgent Project

## Mandatory Rules (EGM + SUPERPOWERS)

### Prices, stock, variants, policies
- Come ONLY from tools reading the source of truth, never LLM memory.
- A deterministic Grounding Validator (plain code) checks every outgoing reply against tool results.

### Tenant isolation
- `tenant_id` on every row, enforced in the data layer, tested.

### No secrets in code
- `.env.example` only. Redact PII in logs/traces.

### WhatsApp
- Respect the 24h window and approved templates for outbound.

### Arabic
- RTL-safe UI, Egyptian dialect + mixed Arabic/English input, multilingual embeddings.

### Report eval metrics, not opinions.

## Framework: EGM + SUPERPOWERS
- Mandatory EGM + SUPERPOWERS framework (https://github.com/obra/superpowers).
- Install check: Claude Code / plugin install superpowers@claude-plugins-official, Antigravity agy plugin, Copilot CLI plugin.
- Skill-to-stage mapping applies (spec, plan, isolation, build, quality, debug, review, done).
- Gates: I approve the spec, then each milestone plan, before any app code is written.

## Product Scope
- MVP = P0-P3. P0 web widget + KB RAG (citations, refuse when unsure) + human handoff.
- P1 catalog sync (mock Shopify first, adapter interface for WooCommerce) + recommendations + product cards (price/variants/Add to Cart/Buy Now) + checkout link.
- P2 WhatsApp Cloud API, then Instagram/Messenger, unified inbox.
- P3 event tracking, revenue funnel (chats -> saw products -> clicked -> orders), order attribution.
- P4+ campaigns/flows, AI reports, email, QA grading, catalog enrichment.

## Dev-Time Agent Roles
- Architect (spec/ADRs) | Test-writer (red tests first) | Implementer(s) per module in worktrees
- Reviewer (requesting-code-review) | Eval-runner (runs evals, reports metrics) | Debugger (systematic-debugging)
- Independent modules suitable for parallel dispatch: gateway adapters, rag/, catalog/ adapters, validators/, widget, analytics.
- Do NOT parallelize tasks that touch the same files or the shared ConversationState contract; land the contract (M0) first.

## Project Structure
```
sales-agent/
  AGENTS.md  README.md
  docs/ { architecture.md, adr/, superpowers/specs/, superpowers/plans/ }
  apps/
    api/src/salesagent/
      core/ (config, logging, db, tenancy, errors, tracing)
      gateway/ (web, whatsapp, instagram, messenger, message model)
      orchestration/ (state.py, router interface, hop/timeout/fallback)
      agents/ router|sales|support|order|handoff each { prompt.md, tools.py, graph.py, tests/ }
      agents/workers/ { campaign, insights, qa_grader, catalog_enrichment }
      validators/ (grounding.py, safety.py)
      rag/ (ingest, chunking, embeddings, retriever)
      catalog/ (adapters/{mock,shopify,woocommerce}.py, sync.py)
      analytics/ (events, funnel, attribution)
      api/ (routers: chat, webhooks, admin, analytics)
    api/tests/ { unit, contract, integration, e2e }
    widget/ (TypeScript embeddable chat, RTL, product cards)
    admin/ (Next.js or Streamlit first)
  evals/ { datasets/{golden_ar_en,router_golden}.jsonl, run_evals.py, judges/ }
  infra/ { docker-compose.yml, Dockerfiles, migrations/ }
  .github/workflows/ci.yml (lint, types, tests, eval gate)