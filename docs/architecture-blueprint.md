# Architecture Blueprint — Language Learning Companion

## 1. Purpose and scope

This blueprint defines the target technical architecture for the Language Learning Companion, including runtime components, data flow, integration boundaries, deployment shape, and non-functional requirements.

## 2. System context

```text
Learner (Web UI)
   │ HTTP + NDJSON stream
   ▼
FastAPI Application
   │ invokes
   ▼
LangGraph Orchestrator (supervisor -> progress/content/quiz)
   ├─ Progress + persistence -> SQLite (profile, topic progress, attempts)
   ├─ Content retrieval -> Weaviate Vector DB
   ├─ Lexical enrichment -> Wiktionary MCP server
   └─ LLM inference -> provider adapters (Gemini/Anthropic)
```

## 3. Logical architecture

```text
┌───────────────────────────────────────────────────────────────────────────┐
│ Frontend (React/Vite)                                                     │
│ - Lesson rendering                                                        │
│ - Quiz interaction                                                        │
│ - Progress sidebar                                                        │
│ - Agent step indicator + stream events                                    │
└───────────────────────────────┬───────────────────────────────────────────┘
                                │ /api/turn, /api/turn/stream, /api/progress
┌───────────────────────────────▼───────────────────────────────────────────┐
│ Backend API (FastAPI)                                                     │
│ - request validation                                                      │
│ - session/thread routing                                                  │
│ - response/state serialization                                            │
│ - error/rate-limit normalization                                          │
└───────────────────────────────┬───────────────────────────────────────────┘
                                │
┌───────────────────────────────▼───────────────────────────────────────────┐
│ LangGraph Runtime                                                         │
│   Supervisor                                                              │
│     ├─ Progress Agent  (topic selection, SRS updates, CEFR progression)  │
│     ├─ Content Agent   (RAG-grounded lesson generation + MCP enrichment) │
│     └─ Quiz Agent      (quiz generation, adaptive difficulty, grading)    │
└─────────────┬──────────────────────────────┬───────────────────────┬──────┘
              │                              │                       │
      ┌───────▼────────┐             ┌───────▼────────┐      ┌──────▼───────┐
      │ SQLite          │             │ Weaviate        │      │ MCP Server    │
      │ - learner state │             │ - vectors/docs  │      │ Wiktionary    │
      │ - attempts      │             │ - semantic query│      │ lookup tools  │
      └─────────────────┘             └─────────────────┘      └──────────────┘
```

## 4. Agent orchestration blueprint

### 4.1 Routing model

- Entry node: `supervisor`
- Route rules:
  - no topic -> `progress`
  - topic but no lesson -> `content`
  - lesson but no quiz -> `quiz`
  - quiz with no answers -> `end`
  - graded quiz -> `progress` (start next cycle)

### 4.2 Shared state contract

Core state fields:

- user and language: `user_id`, `target_language`
- learning context: `cefr_level`, `current_topic`
- lesson artifacts: `lesson_content`, `retrieved_docs`
- assessment artifacts: `quiz`, `quiz_results`
- control field: `next_agent`

### 4.3 Turn lifecycle

1. Client starts turn (optionally with quiz answers).
2. API merges pending grade into checkpoint state.
3. Graph executes nodes until stop condition.
4. Stream endpoint emits live events:
   - `agent_start`
   - `token`
   - `tool_start`
   - `agent_end`
   - `final`
5. UI renders final state and refreshes progress.

## 5. Data architecture

### 5.1 Persistent stores

- SQLite tables:
  - learner profile
  - topic progress (SRS fields: ease, interval, due_at, last_score)
  - quiz attempts
- LangGraph checkpoint DB:
  - per-thread graph state for resumable turns
- Weaviate collection:
  - `source_id`, text, language, level, topic, title, vector

### 5.2 Data flow constraints

- Lesson generation must be grounded in retrieved passages.
- Quiz questions must map to source passage IDs.
- Progress updates use quiz outcomes to drive next due dates and level shifts.

## 6. Integration blueprint

### 6.1 LLM providers

- Provider abstraction supports Gemini and Anthropic.
- Model selection and keys are environment-driven.
- Structured output mode is used for quiz schema safety.

### 6.2 Embeddings and reranking

- Pluggable embedding provider (Google/Voyage).
- Optional reranking stage after vector recall.
- Rate-limit-aware throttling for constrained API tiers.

### 6.3 MCP integration

- FastAPI lifespan opens one long-lived Wiktionary MCP client session.
- Content agent performs term lookup for lexical enrichment.
- Tool-call events are exposed to UI for transparency.

## 7. Deployment blueprint

## 7.1 Environments

- Local/dev:
  - Backend: uv + FastAPI
  - Frontend: Vite dev server with `/api` proxy
  - Weaviate: Docker Compose
- Target production shape:
  - Containerized backend and frontend
  - Managed relational DB (or hardened SQLite replacement)
  - Managed vector DB / Weaviate cluster

### 7.2 Runtime boundaries

- Frontend and backend are independently deployable.
- Vector database and MCP server are externalized dependencies.
- API is the single integration surface for clients.

## 8. Security and reliability blueprint

### 8.1 Security controls (target)

- Authentication and user-bound thread authorization.
- Rate limiting, input validation, and request size limits.
- Secret management via environment/secret manager only.
- CORS restricted by environment.

### 8.2 Reliability controls (target)

- Health endpoints and readiness checks.
- Circuit breaking/retry policy for model/tool outages.
- Structured logs and trace IDs per turn.
- CI gates for test, lint, and build.

## 9. Observability blueprint

Key metrics:

- API latency (`/turn`, `/turn/stream`)
- turn success/error rates
- provider rate-limit events
- retrieval quality metrics (hit@k, MRR, recall)
- learning metrics (quiz score trend, topics due, progression velocity)

## 10. Roadmap-aligned architecture evolution

Phase 1 (stabilize):

- auth, CI/CD, deployment manifests, baseline monitoring.

Phase 2 (scale):

- multi-tenant data model, horizontally scalable API workers, managed persistence.

Phase 3 (product expansion):

- additional languages beyond the shipped Spanish + French pair (Italian/Portuguese are low-cost adds — the Wiktionary MCP already accepts arbitrary `lang_code`),
- voice interaction,
- richer tutoring feedback loops.
