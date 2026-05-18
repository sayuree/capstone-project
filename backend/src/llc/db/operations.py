from datetime import datetime
from typing import Sequence

from sqlmodel import Session, select

from llc.db.models import LearnerProfile, QuizAttempt, TopicProgress


def get_or_create_profile(
    session: Session, user_id: str, cefr_level: str = "A1"
) -> LearnerProfile:
    profile = session.get(LearnerProfile, user_id)
    if profile is None:
        profile = LearnerProfile(user_id=user_id, cefr_level=cefr_level)
        session.add(profile)
        session.commit()
        session.refresh(profile)
    return profile


def update_profile_level(session: Session, user_id: str, cefr_level: str) -> None:
    profile = session.get(LearnerProfile, user_id)
    if profile is not None:
        profile.cefr_level = cefr_level
        session.add(profile)
        session.commit()


def get_topic_progress(
    session: Session, user_id: str, topic: str
) -> TopicProgress | None:
    return session.exec(
        select(TopicProgress).where(
            TopicProgress.user_id == user_id,
            TopicProgress.topic == topic,
        )
    ).first()


def upsert_topic_progress(
    session: Session,
    user_id: str,
    topic: str,
    *,
    ease: float,
    interval_days: int,
    due_at: datetime,
    last_score: float,
) -> TopicProgress:
    row = get_topic_progress(session, user_id, topic)
    if row is None:
        row = TopicProgress(
            user_id=user_id,
            topic=topic,
            ease=ease,
            interval_days=interval_days,
            due_at=due_at,
            last_score=last_score,
        )
    else:
        row.ease = ease
        row.interval_days = interval_days
        row.due_at = due_at
        row.last_score = last_score
    session.add(row)
    session.commit()
    session.refresh(row)
    return row


def get_due_topics(
    session: Session, user_id: str, now: datetime | None = None
) -> Sequence[TopicProgress]:
    now = now or datetime.utcnow()
    return list(
        session.exec(
            select(TopicProgress)
            .where(TopicProgress.user_id == user_id, TopicProgress.due_at <= now)
            .order_by(TopicProgress.due_at)
        ).all()
    )


def get_seen_topics(session: Session, user_id: str) -> set[str]:
    rows = session.exec(
        select(TopicProgress.topic).where(TopicProgress.user_id == user_id)
    ).all()
    return set(rows)


def record_attempt(
    session: Session, user_id: str, topic: str, score: float, total: int
) -> QuizAttempt:
    attempt = QuizAttempt(user_id=user_id, topic=topic, score=score, total=total)
    session.add(attempt)
    session.commit()
    session.refresh(attempt)
    return attempt


def make_topic_state_lookup(engine):
    """Return a callable (user_id, topic) -> dict | None.

    Each invocation opens a short-lived Session against the given engine.
    Used by the Quiz agent to calibrate difficulty against SRS state.
    """

    def lookup(user_id: str, topic: str) -> dict | None:
        with Session(engine) as session:
            prog = get_topic_progress(session, user_id, topic)
            if prog is None:
                return None
            return {
                "seen": True,
                "last_score": prog.last_score,
                "interval_days": prog.interval_days,
                "ease": prog.ease,
            }

    return lookup


def recent_attempts(
    session: Session, user_id: str, limit: int = 5
) -> Sequence[QuizAttempt]:
    return list(
        session.exec(
            select(QuizAttempt)
            .where(QuizAttempt.user_id == user_id)
            .order_by(QuizAttempt.created_at.desc())
            .limit(limit)
        ).all()
    )
