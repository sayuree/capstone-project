"""Quiz agent.

Generates CEFR-appropriate multiple-choice questions grounded in the
lesson + retrieved passages produced by the Content agent.

Grading is intentionally separate: a pure function `grade_quiz()` compares
user-selected indices to the correct ones. The graph's Quiz node only
generates; the API layer calls `grade_quiz()` when the user submits.
"""

from __future__ import annotations

from typing import Callable, TypedDict

from pydantic import BaseModel, Field

from llc.state import LearnerState, QuizItem


class _QuizItemModel(BaseModel):
    question: str = Field(
        description="The quiz question. Can be in the target language or English depending on level."
    )
    choices: list[str] = Field(
        description="Exactly four answer choices. Only one is correct.",
        min_length=4,
        max_length=4,
    )
    answer_index: int = Field(
        description="0-indexed position of the correct choice within `choices`.",
        ge=0,
        le=3,
    )
    explanation: str = Field(
        description="One or two sentences explaining why the correct answer is correct."
    )
    source_doc_indices: list[int] = Field(
        description="1-indexed passage numbers ([#1], [#2], ...) this question is grounded in.",
        min_length=1,
    )


class _QuizModel(BaseModel):
    items: list[_QuizItemModel]


DIFFICULTY_GUIDANCE: dict[str, str] = {
    "new": (
        "FIRST exposure for this learner. Focus on RECOGNITION: can they identify "
        "the concept directly from the lesson? Distractors should be plausible "
        "but clearly distinguishable from the right answer."
    ),
    "fresh": (
        "The learner saw this recently and STRUGGLED (low score). Keep questions "
        "accessible — test the same concept from a slightly different angle so "
        "they get a second chance, but don't pile on hard distractors."
    ),
    "review": (
        "Solid REVIEW. Mix recognition and production. Distractors should target "
        "realistic learner confusions for the target language (wrong tense, wrong "
        "gender, copula confusion like ser/estar or être/avoir, perfective vs "
        "imperfective past)."
    ),
    "mastered": (
        "MASTERED topic — turn up the difficulty. Production-focused questions, "
        "trap distractors (false cognates, idiomatic register mismatches, edge "
        "cases). Test the boundaries of their knowledge."
    ),
}


def derive_difficulty(state: dict | None) -> str:
    """Map SRS state → one of {'new', 'fresh', 'review', 'mastered'}."""
    if state is None or not state.get("seen"):
        return "new"
    score = state.get("last_score")
    interval = state.get("interval_days") or 0
    if score is None or score < 0.6:
        return "fresh"
    if score >= 0.85 and interval >= 7:
        return "mastered"
    return "review"


LANGUAGE_NAMES = {"es": "Spanish", "fr": "French"}


QUIZ_SYSTEM_PROMPT = """\
You are an expert {language_name} tutor writing a short quiz for a learner at CEFR level {level}.

DIFFICULTY: {difficulty}
{difficulty_guidance}

Generate exactly {n} multiple-choice questions grounded EXCLUSIVELY in the provided
passages and the lesson the learner just read.

RULES — non-negotiable:
- Every question must test a concept, grammar point, or vocabulary item that
  appears in the passages. Never invent rules or examples from outside them.
- Exactly 4 choices per question. Wrong choices must be plausible distractors;
  follow the DIFFICULTY guidance above when choosing how aggressive to make them.
- Match vocabulary and grammar complexity to level {level}.
- For each item, set `source_doc_indices` to the [#N] passage numbers it draws from.
- Mix question types across the quiz: vocabulary, grammar form, and reading
  comprehension where possible.
"""

QUIZ_USER_TEMPLATE = """\
Learner level: {level}
Topic: {topic}

Lesson the learner just read:
---
{lesson}
---

Grounding passages:
{passages}

Now produce exactly {n} questions."""


def _build_passages_block(docs: list) -> str:
    return "\n\n".join(
        f"[#{i + 1}] (source: {d['source']})\n{d['text']}"
        for i, d in enumerate(docs)
    )


SrsLookup = Callable[[str, str], dict | None]


def make_quiz_node(
    *,
    llm_invoke: Callable | None = None,
    n_questions: int = 3,
    srs_lookup: SrsLookup | None = None,
) -> Callable[[LearnerState], dict]:
    """Factory so tests can inject a callable that returns a `_QuizModel`,
    plus an optional SRS lookup that returns prior state for the topic
    so the Quiz can calibrate difficulty."""

    cache: dict = {"invoke": llm_invoke}

    def _ensure_invoke() -> Callable:
        if cache["invoke"] is None:
            from llc.llm import make_llm

            llm = make_llm(temperature=0.5, max_tokens=2000)
            cache["invoke"] = llm.with_structured_output(_QuizModel).invoke
        return cache["invoke"]

    def quiz_node(s: LearnerState) -> dict:
        from langchain_core.messages import HumanMessage, SystemMessage

        lesson = s.get("lesson_content")
        docs = list(s.get("retrieved_docs", []))
        topic = s.get("current_topic") or "general practice"
        level = s.get("cefr_level", "A1")
        user_id = s.get("user_id") or "default"
        language = s.get("target_language", "es")
        language_name = LANGUAGE_NAMES.get(language, language.upper())

        if not lesson or not docs:
            return {"quiz": []}

        # Read SRS state for this topic so we can calibrate difficulty.
        # Quiz reading what Progress wrote = real inter-agent context flow.
        topic_state: dict | None = None
        if srs_lookup is not None and s.get("current_topic"):
            try:
                topic_state = srs_lookup(user_id, topic)
            except Exception:
                topic_state = None
        difficulty = derive_difficulty(topic_state)

        prompt = [
            SystemMessage(
                content=QUIZ_SYSTEM_PROMPT.format(
                    level=level,
                    language_name=language_name,
                    n=n_questions,
                    difficulty=difficulty,
                    difficulty_guidance=DIFFICULTY_GUIDANCE[difficulty],
                )
            ),
            HumanMessage(
                content=QUIZ_USER_TEMPLATE.format(
                    level=level,
                    topic=topic,
                    lesson=lesson,
                    passages=_build_passages_block(docs),
                    n=n_questions,
                )
            ),
        ]

        result: _QuizModel = _ensure_invoke()(prompt)

        items: list[QuizItem] = []
        for raw in result.items:
            sids = [
                docs[i - 1]["source_id"]
                for i in raw.source_doc_indices
                if 1 <= i <= len(docs)
            ]
            items.append(
                QuizItem(
                    question=raw.question,
                    choices=list(raw.choices),
                    answer_index=raw.answer_index,
                    explanation=raw.explanation,
                    source_doc_ids=sids,
                )
            )

        return {"quiz": items}

    return quiz_node


quiz_node = make_quiz_node()


class GradedItem(TypedDict):
    question: str
    user_answer_index: int
    correct_answer_index: int
    is_correct: bool
    explanation: str


class QuizGrade(TypedDict):
    score: int
    total: int
    percentage: float
    items: list[GradedItem]


def grade_quiz(quiz: list[QuizItem], user_answers: list[int]) -> QuizGrade:
    """Pure grader. Compares user-selected indices to correct answer indices."""
    if len(user_answers) != len(quiz):
        raise ValueError(
            f"Expected {len(quiz)} answers, got {len(user_answers)}"
        )

    graded: list[GradedItem] = []
    correct_count = 0
    for q, ans in zip(quiz, user_answers):
        is_correct = ans == q["answer_index"]
        if is_correct:
            correct_count += 1
        graded.append(
            GradedItem(
                question=q["question"],
                user_answer_index=ans,
                correct_answer_index=q["answer_index"],
                is_correct=is_correct,
                explanation=q["explanation"],
            )
        )

    total = len(quiz)
    return QuizGrade(
        score=correct_count,
        total=total,
        percentage=correct_count / total if total else 0.0,
        items=graded,
    )
