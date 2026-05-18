"""Progress agent.

Two responsibilities:
1. If quiz_results is present, update SRS state per topic and (optionally)
   adjust the learner's CEFR level based on recent performance.
2. Pick the next current_topic for the Content agent to teach.

Resets the lesson cycle (lesson_content / quiz / quiz_results / retrieved_docs)
so the supervisor routes back through Content → Quiz on the next iteration.
"""

from __future__ import annotations

import json
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from typing import Callable

from sqlmodel import Session

from llc.agents.srs import EASE_DEFAULT, update_srs
from llc.db import get_engine as _default_get_engine
from llc.db.operations import (
    get_or_create_profile,
    get_seen_topics,
    get_topic_progress,
    get_due_topics,
    recent_attempts,
    record_attempt,
    update_profile_level,
    upsert_topic_progress,
)
from llc.state import LearnerState

LEVELS = ["A1", "A2", "B1", "B2", "C1", "C2"]
DEFAULT_CORPUS_PATH = Path("./data/corpus")
LEVEL_UP_THRESHOLD = 0.85
LEVEL_DOWN_THRESHOLD = 0.40
MIN_ATTEMPTS_FOR_LEVEL_CHANGE = 3


def _load_topics(corpus_path: Path) -> list[dict]:
    return json.loads((corpus_path / "passages.json").read_text(encoding="utf-8"))


def _aggregate_quiz_by_topic(quiz: list, results: dict) -> dict[str, tuple[int, int]]:
    per_topic: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    for q, item in zip(quiz, results.get("items", [])):
        for sid in q.get("source_doc_ids", []):
            per_topic[sid][1] += 1
            if item.get("is_correct"):
                per_topic[sid][0] += 1
    return {sid: (c, t) for sid, (c, t) in per_topic.items() if t > 0}


def _apply_srs_updates(
    session: Session,
    user_id: str,
    per_topic: dict[str, tuple[int, int]],
    now: datetime,
) -> None:
    for topic, (correct, total) in per_topic.items():
        score = correct / total
        existing = get_topic_progress(session, user_id, topic)
        ease = existing.ease if existing else EASE_DEFAULT
        interval = existing.interval_days if existing else 1

        upd = update_srs(
            current_ease=ease,
            current_interval_days=interval,
            score=score,
            now=now,
        )
        upsert_topic_progress(
            session, user_id, topic,
            ease=upd.ease,
            interval_days=upd.interval_days,
            due_at=upd.due_at,
            last_score=upd.last_score,
        )
        record_attempt(session, user_id, topic, score=correct, total=total)


def _maybe_adjust_level(session: Session, user_id: str, current_level: str) -> str:
    attempts = recent_attempts(session, user_id, limit=5)
    if len(attempts) < MIN_ATTEMPTS_FOR_LEVEL_CHANGE:
        return current_level

    avg = sum(a.score / a.total for a in attempts if a.total > 0) / len(attempts)
    idx = LEVELS.index(current_level)

    if avg >= LEVEL_UP_THRESHOLD and idx < len(LEVELS) - 1:
        return LEVELS[idx + 1]
    if avg <= LEVEL_DOWN_THRESHOLD and idx > 0:
        return LEVELS[idx - 1]
    return current_level


def _pick_topic(
    session: Session,
    user_id: str,
    cefr_level: str,
    available: list[dict],
    now: datetime,
    language: str | None = None,
) -> str | None:
    if language is not None:
        available = [p for p in available if p.get("language", "es") == language]

    due = get_due_topics(session, user_id, now=now)
    available_ids = {p["id"] for p in available}
    due = [d for d in due if d.topic in available_ids]
    if due:
        return due[0].topic

    allowed = set(LEVELS[: LEVELS.index(cefr_level) + 1])
    seen = get_seen_topics(session, user_id)
    candidates = [p for p in available if p["level"] in allowed and p["id"] not in seen]
    if candidates:
        candidates.sort(key=lambda p: (LEVELS.index(p["level"]), p["id"]))
        return candidates[0]["id"]

    all_at_level = [p for p in available if p["level"] in allowed]
    if not all_at_level:
        return None
    progresses = [get_topic_progress(session, user_id, p["id"]) for p in all_at_level]
    progresses = [p for p in progresses if p is not None]
    if not progresses:
        return all_at_level[0]["id"]
    return min(progresses, key=lambda p: p.due_at).topic


def make_progress_node(
    *,
    engine=None,
    corpus_path: Path | str = DEFAULT_CORPUS_PATH,
    now_fn: Callable[[], datetime] | None = None,
) -> Callable[[LearnerState], dict]:
    cache: dict = {"engine": engine, "topics": None}
    corpus_path = Path(corpus_path)
    _now = now_fn or datetime.utcnow

    def _get_engine():
        if cache["engine"] is None:
            cache["engine"] = _default_get_engine()
        return cache["engine"]

    def _topics() -> list[dict]:
        if cache["topics"] is None:
            cache["topics"] = _load_topics(corpus_path)
        return cache["topics"]

    def progress_node(s: LearnerState) -> dict:
        user_id = s.get("user_id") or "default"
        state_level = s.get("cefr_level", "A1")
        language = s.get("target_language", "es")
        now = _now()

        with Session(_get_engine()) as session:
            profile = get_or_create_profile(session, user_id, cefr_level=state_level)
            current_level = profile.cefr_level

            quiz_results = s.get("quiz_results")
            if quiz_results:
                # Grade-only path: apply SRS + CEFR updates and halt with the
                # graded results still in state. The user advances via /api/next.
                per_topic = _aggregate_quiz_by_topic(
                    list(s.get("quiz", []) or []), quiz_results
                )
                _apply_srs_updates(session, user_id, per_topic, now)
                new_level = _maybe_adjust_level(session, user_id, current_level)
                if new_level != current_level:
                    update_profile_level(session, user_id, new_level)
                    current_level = new_level
                return {
                    "user_id": user_id,
                    "target_language": language,
                    "cefr_level": current_level,
                    "graded_phase": True,
                }

            # Advance path: pick next topic and reset the lesson cycle so the
            # supervisor routes back through Content → Quiz.
            new_topic = _pick_topic(
                session, user_id, current_level, _topics(), now, language=language
            )

        return {
            "user_id": user_id,
            "target_language": language,
            "cefr_level": current_level,
            "current_topic": new_topic,
            "lesson_content": None,
            "retrieved_docs": [],
            "quiz": None,
            "quiz_results": None,
            "graded_phase": False,
        }

    return progress_node


progress_node = make_progress_node()
