import json
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, AsyncIterator

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver
from pydantic import BaseModel
from sqlmodel import Session, select

from llc.agents.content import make_content_node
from llc.agents.quiz import grade_quiz, make_quiz_node
from llc.db import get_engine
from llc.db.models import LearnerProfile, QuizAttempt, TopicProgress
from llc.db.operations import make_topic_state_lookup, recent_attempts
from llc.graph import build_graph
from llc.mcp.client import WiktionaryClient

CHECKPOINT_PATH = Path("./data/langgraph.db")


@asynccontextmanager
async def lifespan(app: FastAPI):
    CHECKPOINT_PATH.parent.mkdir(parents=True, exist_ok=True)
    async with AsyncSqliteSaver.from_conn_string(str(CHECKPOINT_PATH)) as saver:
        async with WiktionaryClient() as wiki:
            content = make_content_node(mcp_lookup=wiki.lookup_words)
            quiz = make_quiz_node(srs_lookup=make_topic_state_lookup(get_engine()))
            app.state.graph = build_graph(
                checkpointer=saver,
                content=content,
                quiz=quiz,
            )
            app.state.mcp = wiki
            yield


app = FastAPI(title="Language Learning Companion", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)


class TurnRequest(BaseModel):
    user_id: str
    target_language: str | None = None
    quiz_answers: list[int] | None = None


class TurnResponse(BaseModel):
    user_id: str
    target_language: str
    cefr_level: str
    current_topic: str | None
    lesson_content: str | None
    retrieved_docs: list[dict]
    quiz: list[dict] | None
    quiz_results: dict | None


class AttemptDTO(BaseModel):
    topic: str
    score: float
    total: float
    created_at: str


class ProgressDTO(BaseModel):
    cefr_level: str
    topics_seen: int
    topics_due: int
    recent_attempts: list[AttemptDTO]


def _serialize_state(s: dict) -> dict:
    return {
        "user_id": s.get("user_id", ""),
        "target_language": s.get("target_language", "es"),
        "cefr_level": s.get("cefr_level", "A1"),
        "current_topic": s.get("current_topic"),
        "lesson_content": s.get("lesson_content"),
        "retrieved_docs": list(s.get("retrieved_docs") or []),
        "quiz": list(s.get("quiz") or []) if s.get("quiz") is not None else None,
        "quiz_results": s.get("quiz_results"),
    }


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


def _is_rate_limit(exc: BaseException) -> bool:
    """Walk the exception chain for any provider rate-limit signal."""
    seen: list[BaseException] = []
    cur: BaseException | None = exc
    while cur is not None and cur not in seen:
        seen.append(cur)
        name = type(cur).__name__
        msg = str(cur).lower()
        if name == "RateLimitError" or "rate limit" in msg or "resource_exhausted" in msg or "429" in msg:
            return True
        cur = cur.__cause__ or cur.__context__
    return False


@app.post("/api/turn", response_model=TurnResponse)
async def turn(req: TurnRequest, request: Request):
    graph = request.app.state.graph
    config: dict[str, Any] = {"configurable": {"thread_id": req.user_id}}

    # If the user submitted quiz answers, grade and merge into state.
    # Tolerant of stale answers: a previous turn may have already advanced past
    # the quiz (e.g. partial failure mid-cycle), in which case we just let the
    # graph resume from wherever the checkpoint is.
    if req.quiz_answers is not None:
        snapshot = await graph.aget_state(config)
        existing = snapshot.values if snapshot else {}
        quiz = existing.get("quiz") or []
        if quiz and len(req.quiz_answers) == len(quiz):
            results = grade_quiz(quiz, req.quiz_answers)
            await graph.aupdate_state(config, {"quiz_results": results})

    initial = {
        "user_id": req.user_id,
        "target_language": req.target_language or "es",
        "cefr_level": "A1",
    }
    try:
        final = await graph.ainvoke(initial, config=config)
    except Exception as exc:
        if _is_rate_limit(exc):
            raise HTTPException(
                status_code=429,
                detail="Rate limited by Voyage or Gemini free tier. Wait ~60s and retry.",
            ) from exc
        raise
    return _serialize_state(final)


@app.get("/api/progress/{user_id}", response_model=ProgressDTO)
def progress(user_id: str) -> dict:
    from datetime import datetime

    engine = get_engine()
    with Session(engine) as session:
        profile = session.get(LearnerProfile, user_id)
        topics_seen = session.exec(
            select(TopicProgress).where(TopicProgress.user_id == user_id)
        ).all()
        now = datetime.utcnow()
        topics_due_count = sum(1 for t in topics_seen if t.due_at <= now)

        attempts = recent_attempts(session, user_id, limit=10)
        recent = [
            {
                "topic": a.topic,
                "score": a.score,
                "total": a.total,
                "created_at": a.created_at.isoformat(),
            }
            for a in attempts
        ]

    return {
        "cefr_level": profile.cefr_level if profile else "A1",
        "topics_seen": len(topics_seen),
        "topics_due": topics_due_count,
        "recent_attempts": recent,
    }


INTERESTING_AGENTS = {"progress", "content", "quiz"}


async def _grade_pending_if_any(graph, config: dict, req: "TurnRequest") -> None:
    """Apply quiz answers to checkpoint (no-op if state is stale)."""
    if req.quiz_answers is None:
        return
    snapshot = await graph.aget_state(config)
    existing = snapshot.values if snapshot else {}
    quiz = existing.get("quiz") or []
    if quiz and len(req.quiz_answers) == len(quiz):
        results = grade_quiz(quiz, req.quiz_answers)
        await graph.aupdate_state(config, {"quiz_results": results})


def _ndjson(event: dict) -> bytes:
    return (json.dumps(event, separators=(",", ":")) + "\n").encode("utf-8")


async def _stream_events(graph, initial: dict, config: dict) -> AsyncIterator[bytes]:
    """Translate LangGraph astream_events into NDJSON for the UI."""
    try:
        async for evt in graph.astream_events(initial, config=config, version="v2"):
            kind = evt.get("event")
            name = evt.get("name")

            if kind == "on_chain_start" and name in INTERESTING_AGENTS:
                yield _ndjson({"type": "agent_start", "agent": name})

            elif kind == "on_chain_end" and name in INTERESTING_AGENTS:
                yield _ndjson({"type": "agent_end", "agent": name})

            elif kind == "on_chat_model_stream":
                chunk = evt.get("data", {}).get("chunk")
                content = getattr(chunk, "content", "") if chunk else ""
                if isinstance(content, list):  # some providers return content blocks
                    content = "".join(
                        b.get("text", "") if isinstance(b, dict) else str(b)
                        for b in content
                    )
                if content:
                    yield _ndjson({"type": "token", "delta": content})

            elif kind == "on_tool_start":
                # MCP tool invocation — show as a side-channel event.
                tool_name = evt.get("name", "tool")
                yield _ndjson({"type": "tool_start", "tool": tool_name})

        # Final state snapshot after the graph terminates
        snapshot = await graph.aget_state(config)
        yield _ndjson({"type": "final", "state": _serialize_state(snapshot.values)})

    except Exception as exc:
        msg = "Rate limited — wait ~60s." if _is_rate_limit(exc) else str(exc)
        yield _ndjson({"type": "error", "message": msg})


@app.post("/api/turn/stream")
async def turn_stream(req: TurnRequest, request: Request):
    graph = request.app.state.graph
    config: dict[str, Any] = {"configurable": {"thread_id": req.user_id}}
    await _grade_pending_if_any(graph, config, req)

    initial = {
        "user_id": req.user_id,
        "target_language": req.target_language or "es",
        "cefr_level": "A1",
    }
    return StreamingResponse(
        _stream_events(graph, initial, config),
        media_type="application/x-ndjson",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@app.post("/api/next/stream")
async def next_stream(req: TurnRequest, request: Request):
    """Advance after a graded turn: clear graded_phase + the lesson cycle, then
    stream the new lesson cycle (advance → content → quiz)."""
    graph = request.app.state.graph
    config: dict[str, Any] = {"configurable": {"thread_id": req.user_id}}
    await graph.aupdate_state(
        config,
        {
            "graded_phase": False,
            "current_topic": None,
            "lesson_content": None,
            "retrieved_docs": [],
            "quiz": None,
            "quiz_results": None,
        },
    )
    initial = {
        "user_id": req.user_id,
        "target_language": req.target_language or "es",
        "cefr_level": "A1",
    }
    return StreamingResponse(
        _stream_events(graph, initial, config),
        media_type="application/x-ndjson",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@app.post("/api/reset/{user_id}")
async def reset(user_id: str, request: Request) -> dict:
    """Wipe the LangGraph checkpoint for a user. Useful for demo resets."""
    graph = request.app.state.graph
    config = {"configurable": {"thread_id": user_id}}
    # Overwriting with a fresh state clears the cycle but preserves SQLite SRS.
    await graph.aupdate_state(
        config,
        {
            "user_id": user_id,
            "current_topic": None,
            "lesson_content": None,
            "retrieved_docs": [],
            "quiz": None,
            "quiz_results": None,
            "graded_phase": False,
        },
    )
    return {"status": "reset"}
