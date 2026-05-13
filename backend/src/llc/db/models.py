from datetime import datetime

from sqlmodel import Field, SQLModel


class LearnerProfile(SQLModel, table=True):
    user_id: str = Field(primary_key=True)
    target_language: str = "es"
    cefr_level: str = "A1"
    created_at: datetime = Field(default_factory=datetime.utcnow)


class TopicProgress(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    user_id: str = Field(index=True)
    topic: str
    ease: float = 2.5
    interval_days: int = 1
    due_at: datetime = Field(default_factory=datetime.utcnow)
    last_score: float | None = None


class QuizAttempt(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    user_id: str = Field(index=True)
    topic: str
    score: float
    total: int
    created_at: datetime = Field(default_factory=datetime.utcnow)
