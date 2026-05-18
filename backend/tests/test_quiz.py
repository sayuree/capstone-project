import pytest

from llc.agents.quiz import (
    _QuizItemModel,
    _QuizModel,
    derive_difficulty,
    grade_quiz,
    make_quiz_node,
)
from llc.state import LearnerState, QuizItem, RetrievedDoc


def _docs() -> list[RetrievedDoc]:
    return [
        RetrievedDoc(
            text="Ser y estar son dos verbos.",
            source="Ser y estar",
            source_id="es-a1-ser-estar",
            score=0.9,
        ),
        RetrievedDoc(
            text="El subjuntivo se usa para deseos.",
            source="El subjuntivo",
            source_id="es-b1-subjuntivo",
            score=0.7,
        ),
    ]


def _state_with_lesson() -> LearnerState:
    return LearnerState(
        current_topic="ser vs estar",
        cefr_level="A1",
        lesson_content="A short lesson about ser and estar.",
        retrieved_docs=_docs(),
    )


def _canned_quiz(source_idx: int = 1) -> _QuizModel:
    return _QuizModel(
        items=[
            _QuizItemModel(
                question="¿Qué verbo se usa para identidad?",
                choices=["ser", "estar", "tener", "haber"],
                answer_index=0,
                explanation="Ser describes identity and permanent traits.",
                source_doc_indices=[source_idx],
            ),
            _QuizItemModel(
                question="¿Qué verbo se usa para ubicación?",
                choices=["ser", "estar", "ir", "hacer"],
                answer_index=1,
                explanation="Estar is used for location and temporary states.",
                source_doc_indices=[source_idx],
            ),
        ]
    )


def test_quiz_node_returns_items_with_correct_shape():
    captured: dict = {}

    def fake_invoke(messages):
        captured["messages"] = messages
        return _canned_quiz()

    node = make_quiz_node(llm_invoke=fake_invoke)
    out = node(_state_with_lesson())

    assert len(out["quiz"]) == 2
    for item in out["quiz"]:
        assert {"question", "choices", "answer_index", "explanation", "source_doc_ids"} <= item.keys()
        assert len(item["choices"]) == 4
        assert 0 <= item["answer_index"] <= 3


def test_quiz_node_maps_source_indices_to_source_ids():
    node = make_quiz_node(llm_invoke=lambda _msgs: _canned_quiz(source_idx=1))
    out = node(_state_with_lesson())

    assert out["quiz"][0]["source_doc_ids"] == ["es-a1-ser-estar"]


def test_quiz_node_skips_out_of_range_source_indices():
    bad = _QuizModel(items=[
        _QuizItemModel(
            question="?",
            choices=["a", "b", "c", "d"],
            answer_index=0,
            explanation="x",
            source_doc_indices=[1, 99],  # 99 is out of range (only 2 docs)
        )
    ])
    node = make_quiz_node(llm_invoke=lambda _msgs: bad)
    out = node(_state_with_lesson())

    assert out["quiz"][0]["source_doc_ids"] == ["es-a1-ser-estar"]


def test_quiz_node_returns_empty_when_no_lesson():
    state = LearnerState(current_topic="x", cefr_level="A1", retrieved_docs=_docs())
    invoked = []
    node = make_quiz_node(llm_invoke=lambda msgs: invoked.append(msgs) or _canned_quiz())

    out = node(state)

    assert out == {"quiz": []}
    assert invoked == []  # LLM never called


def test_quiz_node_returns_empty_when_no_docs():
    state = LearnerState(
        current_topic="x",
        cefr_level="A1",
        lesson_content="some lesson",
        retrieved_docs=[],
    )
    node = make_quiz_node(llm_invoke=lambda _msgs: _canned_quiz())

    out = node(state)

    assert out == {"quiz": []}


def test_quiz_node_prompt_includes_lesson_and_passages_and_level():
    captured: dict = {}

    def fake_invoke(messages):
        captured["system"] = messages[0].content
        captured["user"] = messages[1].content
        return _canned_quiz()

    node = make_quiz_node(llm_invoke=fake_invoke)
    node(_state_with_lesson())

    assert "A1" in captured["system"]
    assert "A short lesson" in captured["user"]
    assert "[#1]" in captured["user"]
    assert "[#2]" in captured["user"]


def test_grade_quiz_all_correct():
    quiz = [
        QuizItem(
            question="Q1", choices=["a", "b", "c", "d"],
            answer_index=2, explanation="e", source_doc_ids=["x"],
        ),
        QuizItem(
            question="Q2", choices=["a", "b", "c", "d"],
            answer_index=0, explanation="e", source_doc_ids=["x"],
        ),
    ]
    result = grade_quiz(quiz, [2, 0])
    assert result["score"] == 2
    assert result["total"] == 2
    assert result["percentage"] == 1.0
    assert all(item["is_correct"] for item in result["items"])


def test_grade_quiz_partial_correct():
    quiz = [
        QuizItem(question="Q1", choices=list("abcd"), answer_index=0, explanation="e", source_doc_ids=[]),
        QuizItem(question="Q2", choices=list("abcd"), answer_index=1, explanation="e", source_doc_ids=[]),
        QuizItem(question="Q3", choices=list("abcd"), answer_index=2, explanation="e", source_doc_ids=[]),
    ]
    result = grade_quiz(quiz, [0, 0, 2])
    assert result["score"] == 2
    assert [it["is_correct"] for it in result["items"]] == [True, False, True]
    assert result["items"][1]["user_answer_index"] == 0
    assert result["items"][1]["correct_answer_index"] == 1


def test_grade_quiz_all_wrong():
    quiz = [QuizItem(question="Q1", choices=list("abcd"), answer_index=0, explanation="e", source_doc_ids=[])]
    result = grade_quiz(quiz, [1])
    assert result["score"] == 0
    assert result["percentage"] == 0.0


def test_grade_quiz_raises_on_length_mismatch():
    quiz = [QuizItem(question="Q1", choices=list("abcd"), answer_index=0, explanation="e", source_doc_ids=[])]
    with pytest.raises(ValueError):
        grade_quiz(quiz, [0, 1])


def test_grade_quiz_handles_empty():
    result = grade_quiz([], [])
    assert result == {"score": 0, "total": 0, "percentage": 0.0, "items": []}


# ---- SRS-driven difficulty calibration ----


def test_derive_difficulty_new_for_none():
    assert derive_difficulty(None) == "new"


def test_derive_difficulty_new_for_unseen():
    assert derive_difficulty({"seen": False}) == "new"


def test_derive_difficulty_fresh_for_low_score():
    assert derive_difficulty({"seen": True, "last_score": 0.3, "interval_days": 1}) == "fresh"


def test_derive_difficulty_review_for_medium():
    assert derive_difficulty({"seen": True, "last_score": 0.7, "interval_days": 3}) == "review"


def test_derive_difficulty_mastered_for_high_and_old():
    assert (
        derive_difficulty({"seen": True, "last_score": 0.95, "interval_days": 14})
        == "mastered"
    )


def test_derive_difficulty_review_for_high_but_recent():
    assert (
        derive_difficulty({"seen": True, "last_score": 0.95, "interval_days": 2})
        == "review"
    )


def _state_for_topic(topic: str = "ser vs estar") -> LearnerState:
    return LearnerState(
        user_id="alice",
        current_topic=topic,
        cefr_level="A1",
        lesson_content="A short lesson.",
        retrieved_docs=_docs(),
    )


def test_quiz_node_calls_srs_lookup_with_user_and_topic():
    captured: dict = {}

    def fake_srs(user_id, topic):
        captured["user_id"] = user_id
        captured["topic"] = topic
        return {"seen": True, "last_score": 0.95, "interval_days": 30}

    node = make_quiz_node(
        llm_invoke=lambda _msgs: _canned_quiz(),
        srs_lookup=fake_srs,
    )
    node(_state_for_topic("rutina diaria"))

    assert captured == {"user_id": "alice", "topic": "rutina diaria"}


def test_quiz_node_injects_mastered_difficulty_for_mastered_topic():
    captured: dict = {}

    def fake_invoke(msgs):
        captured["system"] = msgs[0].content
        return _canned_quiz()

    node = make_quiz_node(
        llm_invoke=fake_invoke,
        srs_lookup=lambda *_: {"seen": True, "last_score": 0.95, "interval_days": 30},
    )
    node(_state_for_topic())

    assert "DIFFICULTY: mastered" in captured["system"]
    assert "trap distractors" in captured["system"].lower() or "false cognates" in captured["system"].lower()


def test_quiz_node_injects_new_difficulty_when_no_srs():
    captured: dict = {}

    def fake_invoke(msgs):
        captured["system"] = msgs[0].content
        return _canned_quiz()

    node = make_quiz_node(llm_invoke=fake_invoke)  # no srs_lookup
    node(_state_for_topic())

    assert "DIFFICULTY: new" in captured["system"]


def test_quiz_node_handles_srs_lookup_exception():
    def broken_srs(user_id, topic):
        raise RuntimeError("DB down")

    node = make_quiz_node(
        llm_invoke=lambda _msgs: _canned_quiz(),
        srs_lookup=broken_srs,
    )

    out = node(_state_for_topic())
    assert len(out["quiz"]) == 2  # still produced a quiz, defaulted to "new"
