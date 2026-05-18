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
| LLMs | Pluggable: **Ollama** (local, default), Gemini (free tier), or Claude. Quiz uses `with_structured_output` so the schema enforces correctness across providers. |
| Embeddings | Pluggable: **Ollama** `nomic-embed-text` (local, default, 768-dim multilingual), Google `gemini-embedding-001`, or Voyage AI `voyage-3` |
| Vector DB | Weaviate (Docker, BYO embeddings; `LessonPassage` collection with `language` + `level` filters) |
| MCP | Wiktionary server (Python `mcp` SDK), per-call `lang_code` |
| API | FastAPI + uvicorn (sync + NDJSON streaming endpoints) |
| DB | SQLite + SQLModel (SRS state, attempts, learner profile) + LangGraph checkpoint DB |
| Frontend | React + Vite + TypeScript + Tailwind |
| Package manager | uv |

## Quickstart

```bash
# 1. One-time: install + start Ollama, pull the two local models (~4.3 GB total)
brew install ollama && brew services start ollama
ollama pull qwen2.5:7b-instruct
ollama pull nomic-embed-text

# 2. Backend
cd backend
uv sync
cp .env.example .env   # defaults to Ollama; no keys needed unless you want LangSmith

# 3. Start Weaviate (required for real ingest + retrieval)
docker compose up -d weaviate

# 4. Ingest the bilingual corpus (Spanish + French) using whichever embedder
#    is configured in .env. Run --reset whenever you change EMBEDDING_PROVIDER
#    so the existing vectors don't poison similarity search.
PYTHONPATH=src uv run python -m llc.rag.ingest --reset

# 5. Start the API
uv run uvicorn --app-dir src llc.api.server:app --reload

# 6. Frontend (separate terminal)
cd ../frontend
npm install
npm run dev   # http://localhost:5173, /api/* proxied to backend on :8000
```

### Observability (LangSmith tracing)

Every LangGraph turn auto-publishes a full trace (supervisor → agents → LLM calls → MCP tool calls) to [LangSmith](https://smith.langchain.com). This is what the demo script's "Architecture overview" beat shows on-camera.

**One-time setup:**

1. Sign up free at https://smith.langchain.com.
2. Click your avatar → **Settings → API Keys → Create API Key**. Copy the `lsv2_pt_…` value.
3. In `backend/.env`, set:
   ```
   LANGSMITH_TRACING=true
   LANGSMITH_API_KEY=lsv2_pt_<your-key>
   LANGSMITH_PROJECT=llc-capstone     # or any name; the project is auto-created on first trace
   ```
4. Restart the backend (`touch backend/src/llc/api/server.py` if `--reload` is on).

**Verifying it works:**

1. Run one turn from the UI (or `curl -X POST http://localhost:8000/api/turn/stream …`).
2. Open https://smith.langchain.com → the project name you set in `.env` → the most recent run should appear within a few seconds.
3. Click the run to see the agent tree, every LLM call with token counts and latencies, and the Wiktionary MCP tool call as a child span.

**Notes:**

- Set `LANGSMITH_TRACING=false` to disable (e.g., when running offline or in CI).
- `.env` is gitignored, so your API key stays local. Never commit it.
- LangSmith works the same way whether the LLM provider is Ollama, Gemini, or Anthropic.

### Switching to a cloud provider (Gemini / Claude / Voyage)

The defaults are local for the demo (no rate limits, no keys). To use cloud:

1. Edit `.env`: set `LLM_PROVIDER=gemini` (or `anthropic`) and/or `EMBEDDING_PROVIDER=google` (or `voyage`), and fill in the matching API key.
2. **Re-ingest** with `--reset` because the vector space changes when the embedder changes.
3. Restart the backend.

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
