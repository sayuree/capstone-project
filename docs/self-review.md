# Self Review — Language Learning Companion

## 1) Project summary

I built a multi-agent language learning companion that combines CEFR-aware lesson generation, retrieval grounding, adaptive quiz workflows, and spaced repetition progress tracking. The system includes a React frontend, FastAPI backend, LangGraph orchestration, Weaviate-based retrieval, and Wiktionary MCP integration.

## 2) What went well

- **Architecture clarity:** Agent responsibilities are clearly separated (`progress`, `content`, `quiz`) with explicit state flow.
- **Strong end-to-end flow:** User journey from topic selection to graded quiz and next-topic recommendation is functional.
- **Grounded content strategy:** RAG + source citations reduced hallucination risk and improved lesson credibility.
- **Adaptive learning logic:** SRS updates and CEFR progression provide personalization beyond static lesson delivery.
- **Bilingual coverage:** Spanish and French ship together on the same agent graph, RAG pipeline, and Wiktionary MCP, with per-language SRS threads so each language has its own progression.
- **Test coverage:** Unit/integration/eval tests gave confidence while iterating and refactoring (99 tests covering retrieval, agents, SRS, per-language CEFR/key-term heuristics, and the eval harness).
- **Frontend UX:** Streaming events made agent behavior understandable to users in real time.

## 3) Challenges and constraints

- **Provider/rate-limit constraints:** Free-tier cloud limits required throttling and robust retry/error handling, and ultimately motivated a local-first Ollama path (`qwen2.5:7b-instruct` + `nomic-embed-text`) so the demo could run without any cloud quota at all.
- **Retrieval quality sensitivity:** Lesson quality varied with corpus coverage and embedding/reranking choices.
- **Stateful orchestration complexity:** Checkpointing and stale-turn handling needed careful API logic — separating grade from advance into two graph passes (and surfacing graded results via `graded_phase`) was the key fix for the "submit and immediately lose your score" UX bug.
- **Production hardening gap:** Auth, CI/CD, and deployment-ready infrastructure are not fully complete yet.

## 4) Technical and professional learning

- Learned how to design and debug **multi-agent orchestration** with explicit routing conditions.
- Improved at building **provider-agnostic abstractions** for LLMs and embeddings.
- Gained experience implementing **streaming backend-to-frontend protocols** (NDJSON event flow).
- Developed stronger discipline around **testable design** through dependency injection and pure-domain functions.
- Improved ability to balance **product UX goals** with system-level constraints (latency, reliability, cost).

## 5) What I would improve next

1. Add authentication, authorization, and per-user security controls.
2. Add CI/CD pipeline with lint/test/build gates and deployment checks.
3. Add more languages on top of the shipped Spanish + French pair (Italian and Portuguese are low-cost adds since the Wiktionary MCP already accepts arbitrary `lang_code`); also deepen per-level coverage in the existing two.
4. Improve recommendation policy for topic selection and remediation loops.
5. Add richer learning analytics dashboards and instructor-facing insights.
6. Prepare cloud-ready deployment architecture (managed DB, observability, scaling).

## 6) Outcome against objectives

- **Objective: Build a complete capstone MVP** -> **Achieved**
- **Objective: Demonstrate adaptive and grounded learning workflow** -> **Achieved**
- **Objective: Establish measurable quality/evaluation workflow** -> **Partially achieved** (good baseline; more real-user metrics needed)
- **Objective: Reach production readiness** -> **In progress**

## 7) Final reflection

This project successfully demonstrates a practical, modular blueprint for AI-assisted language learning. The strongest result is not only that the system works end-to-end, but that it is structured for future growth: better data, stronger reliability, and richer personalization can be added without redesigning the core architecture.
