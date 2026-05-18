# Language Learning Companion

Multi-agent Spanish + French learning companion built with LangGraph, RAG over a CEFR-graded corpus, and a Wiktionary MCP server. Capstone project.

## Architecture

```
┌─────────────┐
│ React (Vite)│  ─── HTTP/SSE ───┐
└─────────────┘                  │
                                 ▼
                       ┌──────────────────┐
                       │  FastAPI (uvicorn)│
                       └────────┬─────────┘
                                │
                       ┌────────▼─────────┐
                       │   LangGraph      │
                       │  ┌────────────┐  │
                       │  │ supervisor │  │
                       │  └─┬──┬───┬───┘  │
                       │    ▼  ▼   ▼      │
                       │  content quiz progress
                       └────┬─────┬───┬───┘
                            │     │   │
                       ┌──────▼┐ ┌▼──┐ ┌▼────┐
                       │Weaviate│ │MCP│ │SQLite
                       │  RAG   │ │Wikt│ │ SRS │
                       └────────┘ └───┘ └─────┘
```

**Agents**
- **Content** — RAG over a bilingual (Spanish + French) CEFR-tagged corpus; generates lessons grounded in retrieved passages.
- **Quiz** — generates multiple-choice questions from the lesson; grades user answers.
- **Progress** — tracks CEFR level + SRS (spaced repetition) state in SQLite; chooses next topic. SRS state is per-user, so the two languages share a UI but have independent progress threads.

**MCP integration** — Wiktionary MCP server provides on-demand definitions, conjugations, and example sentences. Called by Content and Quiz agents as a tool.

## Stack

| Layer | Choice |
|-------|--------|
| Orchestration | LangGraph (supervisor pattern, shared `LearnerState`) |
| LLMs | Claude Opus 4.7 (supervisor), Sonnet 4.6 (agents), Haiku 4.5 (grader) |
| Embeddings | Voyage AI `voyage-3` (multilingual) |
| Vector DB | Weaviate (Docker, BYO Voyage embeddings) |
| MCP | Wiktionary server (Python `mcp` SDK) |
| API | FastAPI + uvicorn |
| DB | SQLite + SQLModel |
| Frontend | React + Vite + TypeScript + Tailwind |
| Package manager | uv |

## Quickstart

```bash
# Backend
cd backend
uv sync
cp .env.example .env   # fill in ANTHROPIC_API_KEY, VOYAGE_API_KEY

# Start Weaviate (required for real ingest + retrieval)
docker compose up -d weaviate

# Run a real ingest of the corpus into Weaviate
PYTHONPATH=src uv run python -m llc.rag.ingest

# Upgrading from a pre-rename install? Drop the legacy SpanishPassage collection
# and reseed the new LessonPassage one in a single pass:
# PYTHONPATH=src uv run python -m llc.rag.ingest --reset --drop-legacy

# Start the API
uv run uvicorn --app-dir src llc.api.server:app --reload

# Frontend (separate terminal)
cd frontend
npm install
npm run dev   # http://localhost:5173, /api/* proxied to backend on :8000
```

> **Note** — `pyproject.toml` sets `tool.uv.package = false` (we're not building llc as a wheel — it's a dev workspace). `pytest` picks up `src/` via the `pythonpath` setting; for ad-hoc scripts use `PYTHONPATH=src` or `uvicorn --app-dir src`.

## Testing

```bash
cd backend

# Unit tests — use InMemoryStore + fake embedder, no external services needed
uv run pytest

# Integration tests — require Weaviate (and VOYAGE_API_KEY for semantic test)
docker compose up -d weaviate
uv run pytest -m integration
```

`pytest` is configured with `pythonpath = ["src"]` so the `llc` package imports without an editable install (see the uv-on-macOS note below).

## Layout

```
backend/
  src/llc/
    agents/     # supervisor, content, quiz, progress
    rag/        # store protocol, Weaviate impl, ingest, retriever, embedder
    mcp/        # Wiktionary MCP client
    db/         # SQLModel schemas
    api/        # FastAPI app
  data/
    corpus/     # raw Spanish + French passages (CEFR-tagged JSON)
  docker-compose.yml   # Weaviate service
  tests/
frontend/       # React + Vite
docs/           # demo script, architecture notes
```
