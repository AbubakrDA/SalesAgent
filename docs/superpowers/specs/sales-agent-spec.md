# SalesAgent Specification

## Overview
Multi-tenant, multi-agent AI sales platform for e-commerce stores (Arabic Egyptian dialect + English first). Supports web chat, WhatsApp, Instagram, and Messenger channels. Recommends products with rich cards, sends Buy Now/checkout links, handles handoff to humans, and reports revenue funnel with order attribution.

## Milestones

### M0 Foundations
- Scaffold, CI, Docker Compose, migrations
- Tenancy (tenant_id on every row)
- Tracing and ConversationState contract
- AgentRouter interface
- Contract tests

### M1 Web chat + Support agent
- WS chat connection
- KB ingestion and hybrid retriever (SQL filters + vector + keyword)
- Cited answers with confidence scores
- Refusal when unsure + handoff to human
- Rule-based router (AgentRouter interface)

### M2 Sales agent + catalog
- Catalog sync: mock Shopify adapter first, then WooCommerce adapter interface
- Product card rendering: price, variants, Add to Cart, Buy Now
- Checkout link generation
- Price/stock validator (deterministic grounding)
- LLM supervisor (fast model, routing only)

### M3 Channels + Order/Handoff
- WhatsApp Cloud API: signature verification, template messages, 24h window
- Instagram/Messenger webhooks
- Unified inbox across all channels
- Human takeover (handoff agent)
- Conversation state persistence

### M4 Analytics + workers
- Event tracking: chats -> saw products -> clicked -> orders
- Revenue funnel with order attribution (configurable window N)
- Campaign agent
- Insights agent
- QA grader agent
- Catalog enrichment agent

### M5 Hardening
- QA grader automated grading
- Rate limits per tenant
- Prompt injection tests
- PII redaction in logs/traces
- Cost/latency budgets
- Load test
- Runbook

## Channels

### Web Chat
- WebSocket connection
- Message model: `{id, tenant_id, channel, role, content, timestamp, metadata}`
- Idempotency keys for outgoing messages

### WhatsApp
- Cloud API signature verification
- Template messages within 24h window
- Approved templates only for outbound
- Status webhooks for message delivery

### Instagram/Messenger
- Webhook verification for subscriptions
- Page/scoped ID handling
- Same message model normalization

## Core Components

### Gateway Layer
- Signature verification (per channel)
- Message normalization to shared model
- Idempotency key generation/validation
- Rate limiting per tenant

### Orchestration Layer
- ConversationState (Pydantic model, typed, shared between agents)
- AgentRouter interface (rule-based first, LLM supervisor later)
- Hop/timeout/fallback mechanics
- Max 2 hops per turn
- Per-agent timeouts

### Agent Types

#### Sales Agent
- Tools: catalog_search, product_card, checkout_link, collect_lead
- Product recommendations with rich cards
- Checkout link generation with price/stock validation
- Lead collection when product not suitable

#### Support Agent
- Tools: kb_search, policy_lookup, escalate
- Knowledge base search with citations
- Policy lookup with grounding validator
- Escalation to human when needed

#### Order Agent
- Tools: order_status, return_status (read-only first)
- Order lookup by ID or tenant filter
- Return status checking

#### Handoff Agent
- Tools: summarize_conversation, handoff_to_human
- Conversation summarization before handoff
- Pauses bot during human takeover
- Resumes bot after handoff

### Grounding Validator (deterministic)
- Checks every outgoing reply against source of truth
- Validates: prices, stock, variants, policies
- Refuses or corrects mismatches
- Emits grounding audit log

### RAG Layer
- KB ingestion from multiple sources
- Chunking with Arabic/English mixed content support
- Embeddings: multilingual (arabic+english)
- Hybrid retrieval: SQL filters + vector search + keyword
- Citation generation with source attribution

### Catalog Layer
- Mock Shopify adapter (sync endpoint, price/stock)
- WooCommerce adapter interface (same contract)
- Sync job: daily catalog refresh
- Variant resolution
- Price formatting (Arabic numeral + EGP/USD)

### Analytics Layer
- Event types: `chat_started`, `product_viewed`, `product_clicked`, `checkout_started`, `order_placed`
- Funnel: chats -> saw products -> clicked -> orders
- Order attribution: order within N days of chat that showed/clicked product
- Dashboard data for revenue attribution

### Tenancy
- `tenant_id` on every database row
- Row-level security enforced in data layer
- Tenant isolation in all queries
- Multi-tenant routing in gateway

## Tracing & Observability
- OpenTelemetry + Langfuse or equivalent
- One parent trace across all agents
- Per-agent spans with attributes
- Grounding validator audit logs
- Performance metrics (latency, cost per request)

## Security & Compliance
- No secrets in code (.env.example only)
- PII redaction in logs and traces
- Arabic: RTL-safe UI, Egyptian dialect support
- Mixed Arabic/English input processing
- Multilingual embeddings for retrieval
- WhatsApp 24h window compliance
- Approved templates only for outbound

## Evaluation
- Golden dataset: `evals/datasets/golden_ar_en.jsonl` (Arabic/English conversations)
- Router golden dataset: `evals/datasets/router_golden.jsonl`
- Groundingness target: >=90% on 30 golden FAQ conversations
- Zero invented policies
- Routing accuracy target to be met
- Funnel matches seeded fixtures exactly

## Risks
- LLM invented prices/stock (mitigated by grounding validator)
- Multi-tenant data leakage (mitigated by tenant_id enforcement)
- Arabic RTL layout issues (mitigated by RTL-safe UI testing)
- WhatsApp 24h window violations (mitigated by template service layer)
- Language mixing confusion in retrieval (mitigated by multilingual embeddings)

## Dependencies
- Python 3.12
- FastAPI
- LangGraph
- SQLAlchemy + Alembic
- PostgreSQL + pgvector
- Redis
- pytest, ruff, mypy
- uv (package manager)
- Docker Compose
- Chart.js (widget analytics charts)