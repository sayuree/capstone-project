# Executive Summary — Language Learning Companion

## 1) Problem statement and project objectives (why this project exists)

Language learners often face three recurring gaps in existing tools:

- content is not consistently aligned to proficiency level,
- practice is not adaptively scheduled over time,
- explanations are not grounded in reliable sources.

This project exists to address those gaps with an AI-native learning workflow that is:

- **level-aware** (CEFR-aligned lesson and quiz generation),
- **adaptive** (SRS-based review and progression),
- **grounded** (RAG over curated corpus + dictionary lookups via MCP).

Primary objectives:

- Build a production-shaped capstone MVP demonstrating multi-agent orchestration.
- Provide an end-to-end learner loop: topic selection → lesson → quiz → progress update.
- Validate retrieval quality and maintain a testable architecture suitable for iteration.

## 2) Key technical decisions and architecture highlights

### Architecture

- **Frontend:** React + Vite + TypeScript + Tailwind.
- **API layer:** FastAPI with synchronous and streaming turn endpoints.
- **Orchestration:** LangGraph state machine with supervisor pattern.
- **Agents:**
  - `progress` agent selects topics and updates SRS + CEFR,
  - `content` agent generates grounded lessons,
  - `quiz` agent generates and grades MCQs with difficulty calibration.
- **Persistence:** SQLite (learner profile, attempts, topic progress) + LangGraph checkpoint DB.
- **Retrieval:** Weaviate vector store with pluggable embedding/reranking pipeline.
- **Tooling integration:** Wiktionary MCP server/client for lexical enrichment.

### Notable technical decisions

- Chosen **typed shared state** (`LearnerState`) to keep inter-agent contracts explicit.
- Implemented **provider-agnostic LLM/embedding factories** covering local Ollama (default), Gemini, and Anthropic for LLMs and Ollama, Google, and Voyage for embeddings — switching is one `.env` flip plus a corpus re-ingest. The local default means the demo runs without rate limits or cloud keys.
- Added **NDJSON streaming events** (`agent_start`, `token`, `tool_start`, `final`) for transparent UX.
- Preserved **testability via dependency injection** (fake LLM/retriever/SRS hooks).
- Separated **pure grading and SRS logic** from transport/framework code to reduce coupling.

## 3) Results, findings, and business value

### Results and findings

- End-to-end multi-agent cycle is functioning with UI-level streaming feedback.
- Bilingual support ships out of the box: Spanish and French share the same agent graph, RAG pipeline, and Wiktionary MCP path, with per-user SRS threads kept independent per language.
- Backend test suite is substantial (99 test cases discovered) across:
  - retrieval/ingest,
  - agent behavior (including per-language key-term extraction),
  - SRS and CEFR heuristics (per-language complexity tagging),
  - evaluation harness.
- Retrieval evaluation workflow is implemented (hit@k, MRR, optional Ragas recall) and can be run against real services.
- Frontend build is successful and lightweight enough for demo usage.

### Business value

- Demonstrates a practical blueprint for **adaptive tutoring at lower marginal cost** than human-only instruction.
- Creates a path to **measurable learning outcomes** through quiz attempts, spaced review, and progression tracking.
- Supports **faster product iteration** due to modular components (agent, retriever, UI, tool integrations).
- Provides reusable architecture for expansion to additional languages and modalities.

## 4) Lessons learned and potential next steps

### Lessons learned

- Multi-agent workflows are easier to reason about when routing logic remains simple and state contracts are strict.
- Grounded generation quality depends heavily on retrieval quality and corpus coverage.
- Streaming intermediate events significantly improves perceived responsiveness and debuggability.
- Evaluation harnesses are essential early, even before full production hardening.

### Potential next steps

1. **Production readiness:** add authentication, tenant isolation, and stronger API guardrails.
2. **Reliability:** add CI/CD checks (lint/test/build), error budgets, and observability dashboards.
3. **Data quality:** expand and rebalance corpus by level/topic/language.
4. **Personalization:** improve mastery modeling and topic recommendation policy.
5. **Learning UX:** add corrective feedback loops, hints, and session goals.
6. **Platform scale:** move persistence/checkpointing to managed services for multi-instance deployment.
7. **Product expansion:** voice mode, mobile UX, and teacher/admin reporting.
