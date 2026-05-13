# Language Learning Companion

Multi-agent Spanish learning companion built with LangGraph, RAG over a CEFR-graded corpus, and a Wiktionary MCP server. Capstone project.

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
                       ┌────▼─┐ ┌─▼─┐ ┌▼────┐
                       │Chroma│ │MCP│ │SQLite
                       │ RAG  │ │Wikt│ │ SRS │
                       └──────┘ └───┘ └─────┘
```

**Agents**
- **Content** — RAG over Spanish corpus (CEFR-tagged), generates lessons grounded in retrieved passages.
- **Quiz** — generates multiple-choice questions from the lesson; grades user answers.
- **Progress** — tracks CEFR level + SRS (spaced repetition) state in SQLite; chooses next topic.

**MCP integration** — Wiktionary MCP server provides on-demand definitions, conjugations, and example sentences. Called by Content and Quiz agents as a tool.

## Stack

| Layer | Choice |
|-------|--------|
| Orchestration | LangGraph (supervisor pattern, shared `LearnerState`) |
| LLMs | Claude Opus 4.7 (supervisor), Sonnet 4.6 (agents), Haiku 4.5 (grader) |
| Embeddings | Voyage AI `voyage-3` (multilingual) |
| Vector DB | Chroma (local persistence) |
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
uv run pytest                          # unit tests
uv run pytest tests/test_adversarial.py # negative + adversarial cases
```

## Layout

```
backend/
  src/llc/
    agents/     # supervisor, content, quiz, progress
    rag/        # ingest + retrieve over Chroma
    mcp/        # Wiktionary MCP client
    db/         # SQLModel schemas
    api/        # FastAPI app
  data/
    corpus/     # raw Spanish docs (CEFR-tagged)
    chroma/     # vector DB persistence (gitignored)
  tests/
frontend/       # React + Vite
docs/           # demo script, architecture notes
```
