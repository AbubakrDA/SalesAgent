# M1 Web chat + Support agent Plan

## Objective
Build web chat (WebSocket), KB ingestion, hybrid retriever (SQL filters + vector + keyword), cited answers with confidence scores, refusal when unsure + handoff to human, and rule-based router.

## Milestone: M1

### Tasks (ordered, red tests first)

1. **WebSocket chat endpoint**
   - File: `apps/api/src/salesagent/gateway/web/router.py`
   - File: `apps/api/src/salesagent/gateway/web/ws.py`
   - Connect: FastAPI WebSocket, authenticate tenant, normalize to Message model
   - Test: connect/disconnect, tenant isolation, message echo
   
2. **KB ingestion pipeline**
   - File: `apps/api/src/salesagent/rag/ingest.py`
   - File: `apps/api/src/salesagent/rag/chunking.py`
   - Support: Arabic Egyptian + English mixed content
   - Test: ingest 50 FAQ entries, chunking preserves language boundaries
   
3. **Hybrid retriever**
   - File: `apps/api/src/salesagent/rag/retriever.py`
   - Combine: SQL filter (tenant_id, product_id) + vector similarity (pgvector) + keyword (trigram)
   - Confidence score per result
   - Test: hybrid query returns grounded results with citations, Arabic queries work
   
4. **Cited answer generation**
   - File: `apps/api/src/salesagent/agents/support/prompt.md`
   - File: `apps/api/src/salesagent/agents/support/tools.py`
   - Format: answer + sources + confidence score
   - Refuse when confidence < threshold (e.g., 0.6)
   - Test: known answer returns with citation, unknown answer refuses with handoff prompt
   
5. **Rule-based router (AgentRouter)**
   - File: `apps/api/src/salesagent/core/router.py` - extend from M0
   - Intent patterns: `product_question` -> sales, `policy_question` -> support, `small_talk` -> handoff
   - Test: router directs 100% of support-type queries to support agent
   
6. **Handoff to human**
   - File: `apps/api/src/salesagent/agents/handoff/tools.py`
   - Pause bot, store conversation summary, notify human via dashboard
   - Test: handoff triggers, bot state pauses, resume after human interaction
   
7. **Grounding validator for support answers**
   - File: `apps/api/src/salesagent/validators/grounding.py`
   - Validate: no invented policies, prices, or stock in support replies
   - Cross-check KB results against source of truth
   - Test: 0 invented policies on 30 golden FAQ conversations
   
8. **M1 contract tests**
   - File: `api/tests/unit/test_websocket.py`
   - File: `api/tests/unit/test_hybrid_retriever.py`
   - File: `api/tests/unit/test_cited_answers.py`
   - File: `api/tests/unit/test_router.py`
   - File: `api/tests/unit/test_handoff.py`

## Acceptance Criteria (M1 Done)
- >=90% groundedness on 30 golden FAQ conversations (Arabic + English)
- 0 invented policies in support answers
- WebSocket chat: connect, send, receive, disconnect all work with tenant isolation
- Hybrid retriever: SQL filter + vector + keyword combine correctly
- Cited answers: format answer + sources + confidence, refuse when unsure
- Handoff: bot pauses, summary stored, resume works

## Risks
- Arabic RTL layout breaks WS message rendering (mitigate: test with Arabic font, enforce dir="rtl")
- Language mixing confuses retriever (mitigate: multilingual embeddings, query preprocessing)
- Confidence threshold too low/high (mitigate: tune on golden set, report metrics)

## Parallel Worktrees (M1)
- `worktree: rag-implementer` - ingest, chunking, retriever (agent: default)
- `worktree: support-agent` - tools, prompts, grounding validator (agent: default)
- `worktree: test-writer` - unit tests for all M1 components
- These worktrees share the ConversationState contract from M0; no free-text relays