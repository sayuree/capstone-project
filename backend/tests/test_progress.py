import json
from datetime import datetime, timedelta
from pathlib import Path

import pytest
from sqlmodel import Session, SQLModel, create_engine

from llc.agents.progress import make_progress_node
from llc.db.models import LearnerProfile, QuizAttempt, TopicProgress
from llc.db.operations import (
    get_or_create_profile,
    get_topic_progress,
    recent_attempts,
    upsert_topic_progress,
)
from llc.state import LearnerState, QuizItem


@pytest.fixture
def engine():
    eng = create_engine("sqlite://", connect_args={"check_same_thread": False})
    SQLModel.metadata.create_all(eng)
    yield eng


@pytest.fixture
def corpus(tmp_path: Path) -> Path:
    passages = [
        {"id": "t-a1-a", "level": "A1", "topic": "x", "title": "A1-A", "content_es": "..."},
        {"id": "t-a1-b", "level": "A1", "topic": "y", "title": "A1-B", "content_es": "..."},
        {"id": "t-a2-a", "level": "A2", "topic": "z", "title": "A2-A", "content_es": "..."},
        {"id": "t-b1-a", "level": "B1", "topic": "w", "title": "B1-A", "content_es": "..."},
    ]
    (tmp_path / "passages.json").write_text(json.dumps(passages), encoding="utf-8")
    return tmp_path


@pytest.fixture
def fixed_now():
    t = datetime(2026, 1, 1, 12, 0, 0)
    return t, lambda: t


def _quiz_results(items: list[dict]) -> dict:
    return {
        "score": sum(1 for i in items if i["is_correct"]),
        "total": len(items),
        "percentage": sum(1 for i in items if i["is_correct"]) / max(len(items), 1),
        "items": items,
    }


def test_picks_a1_topic_for_new_learner(engine, corpus, fixed_now):
    now, now_fn = fixed_now
    node = make_progress_node(engine=engine, corpus_path=corpus, now_fn=now_fn)

    out = node(LearnerState(user_id="u1", cefr_level="A1"))

    assert out["current_topic"] in {"t-a1-a", "t-a1-b"}
    assert out["cefr_level"] == "A1"
    assert out["lesson_content"] is None
    assert out["quiz"] is None
    assert out["quiz_results"] is None
    assert out["graded_phase"] is False


def test_creates_profile_on_first_call(engine, corpus, fixed_now):
    _, now_fn = fixed_now
    node = make_progress_node(engine=engine, corpus_path=corpus, now_fn=now_fn)

    node(LearnerState(user_id="u1", cefr_level="A2"))

    with Session(engine) as s:
        profile = s.get(LearnerProfile, "u1")
        assert profile is not None
        assert profile.cefr_level == "A2"


def test_filters_topics_by_level(engine, corpus, fixed_now):
    _, now_fn = fixed_now
    node = make_progress_node(engine=engine, corpus_path=corpus, now_fn=now_fn)

    out = node(LearnerState(user_id="u1", cefr_level="A1"))

    assert not out["current_topic"].startswith("t-a2")
    assert not out["current_topic"].startswith("t-b1")


def test_quiz_results_update_srs(engine, corpus, fixed_now):
    now, now_fn = fixed_now
    node = make_progress_node(engine=engine, corpus_path=corpus, now_fn=now_fn)

    quiz: list[QuizItem] = [
        {
            "question": "Q1", "choices": list("abcd"), "answer_index": 0,
            "explanation": "e", "source_doc_ids": ["t-a1-a"],
        },
        {
            "question": "Q2", "choices": list("abcd"), "answer_index": 0,
            "explanation": "e", "source_doc_ids": ["t-a1-a"],
        },
    ]
    results = _quiz_results([
        {"question": "Q1", "user_answer_index": 0, "correct_answer_index": 0,
         "is_correct": True, "explanation": "e"},
        {"question": "Q2", "user_answer_index": 0, "correct_answer_index": 0,
         "is_correct": True, "explanation": "e"},
    ])

    node(LearnerState(
        user_id="u1", cefr_level="A1",
        quiz=quiz, quiz_results=results,
    ))

    with Session(engine) as s:
        prog = get_topic_progress(s, "u1", "t-a1-a")
        assert prog is not None
        assert prog.last_score == 1.0
        assert prog.interval_days >= 1
        assert prog.due_at > now

        attempts = recent_attempts(s, "u1")
        assert len(attempts) == 1
        assert attempts[0].topic == "t-a1-a"


def test_quiz_results_record_attempt_per_topic(engine, corpus, fixed_now):
    _, now_fn = fixed_now
    node = make_progress_node(engine=engine, corpus_path=corpus, now_fn=now_fn)

    quiz = [
        {"question": f"Q{i}", "choices": list("abcd"), "answer_index": 0,
         "explanation": "e", "source_doc_ids": [topic]}
        for i, topic in enumerate(["t-a1-a", "t-a1-b"])
    ]
    results = _quiz_results([
        {"question": "Q0", "user_answer_index": 0, "correct_answer_index": 0,
         "is_correct": True, "explanation": "e"},
        {"question": "Q1", "user_answer_index": 0, "correct_answer_index": 0,
         "is_correct": False, "explanation": "e"},
    ])

    node(LearnerState(user_id="u1", cefr_level="A1", quiz=quiz, quiz_results=results))

    with Session(engine) as s:
        attempts = recent_attempts(s, "u1", limit=10)
        topics = {a.topic: a.score for a in attempts}
        assert topics == {"t-a1-a": 1.0, "t-a1-b": 0.0}


def test_level_up_after_consistently_high_scores(engine, corpus, fixed_now):
    _, now_fn = fixed_now
    node = make_progress_node(engine=engine, corpus_path=corpus, now_fn=now_fn)

    with Session(engine) as s:
        get_or_create_profile(s, "u1", cefr_level="A1")
        # Seed 5 perfect attempts at A1
        for i in range(5):
            s.add(QuizAttempt(user_id="u1", topic=f"t-a1-{i}", score=1.0, total=1.0))
        s.commit()

    quiz = [{"question": "Q", "choices": list("abcd"), "answer_index": 0,
             "explanation": "e", "source_doc_ids": ["t-a1-a"]}]
    results = _quiz_results([
        {"question": "Q", "user_answer_index": 0, "correct_answer_index": 0,
         "is_correct": True, "explanation": "e"},
    ])

    out = node(LearnerState(user_id="u1", cefr_level="A1", quiz=quiz, quiz_results=results))
    assert out["cefr_level"] == "A2"


def test_level_down_after_consistently_low_scores(engine, corpus, fixed_now):
    _, now_fn = fixed_now
    node = make_progress_node(engine=engine, corpus_path=corpus, now_fn=now_fn)

    with Session(engine) as s:
        get_or_create_profile(s, "u1", cefr_level="B1")
        for i in range(5):
            s.add(QuizAttempt(user_id="u1", topic=f"t-{i}", score=0.0, total=1.0))
        s.commit()

    quiz = [{"question": "Q", "choices": list("abcd"), "answer_index": 0,
             "explanation": "e", "source_doc_ids": ["t-a1-a"]}]
    results = _quiz_results([
        {"question": "Q", "user_answer_index": 1, "correct_answer_index": 0,
         "is_correct": False, "explanation": "e"},
    ])

    out = node(LearnerState(user_id="u1", cefr_level="B1", quiz=quiz, quiz_results=results))
    assert out["cefr_level"] == "A2"


def test_prefers_due_topic_over_new(engine, corpus, fixed_now):
    now, now_fn = fixed_now
    node = make_progress_node(engine=engine, corpus_path=corpus, now_fn=now_fn)

    with Session(engine) as s:
        get_or_create_profile(s, "u1", cefr_level="A1")
        # t-a1-a is due
        upsert_topic_progress(
            s, "u1", "t-a1-a",
            ease=2.5, interval_days=1,
            due_at=now - timedelta(days=1),
            last_score=0.5,
        )
        # t-a1-b is NOT due
        upsert_topic_progress(
            s, "u1", "t-a1-b",
            ease=2.5, interval_days=10,
            due_at=now + timedelta(days=10),
            last_score=1.0,
        )

    out = node(LearnerState(user_id="u1", cefr_level="A1"))
    assert out["current_topic"] == "t-a1-a"


def test_grade_path_halts_and_keeps_lesson_cycle_visible(engine, corpus, fixed_now):
    """When quiz_results is present, progress applies SRS and sets graded_phase=True
    so the supervisor halts the graph with the graded quiz still in state. The
    user advances explicitly via /api/next."""
    _, now_fn = fixed_now
    node = make_progress_node(engine=engine, corpus_path=corpus, now_fn=now_fn)

    quiz: list[QuizItem] = [{
        "question": "Q", "choices": list("abcd"), "answer_index": 0,
        "explanation": "e", "source_doc_ids": ["t-a1-a"],
    }]
    results = _quiz_results([{
        "question": "Q", "user_answer_index": 0, "correct_answer_index": 0,
        "is_correct": True, "explanation": "e",
    }])

    out = node(LearnerState(
        user_id="u1", cefr_level="A1",
        current_topic="t-a1-a", lesson_content="lesson text",
        quiz=quiz, quiz_results=results,
    ))

    # SRS was applied (verified via DB in other tests).
    # Critically, the grade path does NOT pick a new topic or clear the cycle:
    assert out.get("graded_phase") is True
    assert "current_topic" not in out  # left intact for the UI
    assert "lesson_content" not in out
    assert "quiz" not in out
    assert "quiz_results" not in out


def test_no_topics_at_level_returns_none(engine, tmp_path: Path, fixed_now):
    empty_corpus = tmp_path / "empty"
    empty_corpus.mkdir()
    (empty_corpus / "passages.json").write_text("[]", encoding="utf-8")
    _, now_fn = fixed_now
    node = make_progress_node(engine=engine, corpus_path=empty_corpus, now_fn=now_fn)

    out = node(LearnerState(user_id="u1", cefr_level="A1"))
    assert out["current_topic"] is None
