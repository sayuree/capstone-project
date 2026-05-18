from typing import Annotated, Literal, TypedDict

from langgraph.graph.message import add_messages

CEFRLevel = Literal["A1", "A2", "B1", "B2", "C1", "C2"]
NextAgent = Literal["content", "quiz", "progress", "end"]


class RetrievedDoc(TypedDict):
    text: str
    source: str  # display name (title or source_id) — for the lesson UI
    source_id: str  # stable id — for citations + eval matching
    score: float


class QuizItem(TypedDict):
    question: str
    choices: list[str]
    answer_index: int
    explanation: str
    source_doc_ids: list[str]


class LearnerState(TypedDict, total=False):
    messages: Annotated[list, add_messages]
    user_id: str
    target_language: str
    cefr_level: CEFRLevel
    current_topic: str | None
    lesson_content: str | None
    retrieved_docs: list[RetrievedDoc]
    quiz: list[QuizItem] | None
    quiz_results: dict | None
    # True after the progress agent has applied SRS for a graded quiz but
    # before the user has chosen to advance. Halts the supervisor so the
    # graded results stay visible in the UI.
    graded_phase: bool
    next_agent: NextAgent
