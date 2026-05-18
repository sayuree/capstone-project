"""Spaced-repetition update (SM-2-flavored).

Pure function — no DB, no LLM. Given a learner's current ease/interval and
their fresh score in [0.0, 1.0], returns the next ease/interval/due_at.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta

EASE_MIN = 1.3
EASE_MAX = 2.8
EASE_DEFAULT = 2.5


@dataclass(frozen=True)
class SrsUpdate:
    ease: float
    interval_days: int
    due_at: datetime
    last_score: float


def update_srs(
    *,
    current_ease: float,
    current_interval_days: int,
    score: float,
    now: datetime | None = None,
) -> SrsUpdate:
    now = now or datetime.utcnow()
    score = max(0.0, min(1.0, score))

    if score < 0.6:
        # Fail: reset interval, decrease ease
        new_ease = max(EASE_MIN, current_ease - 0.2)
        new_interval = 1
    elif score < 0.8:
        # Partial: keep ease, modest interval increase
        new_ease = current_ease
        new_interval = max(1, int(current_interval_days * current_ease * 0.7))
    else:
        # Good: small ease boost, full interval increase
        new_ease = min(EASE_MAX, current_ease + 0.1)
        new_interval = max(1, int(current_interval_days * current_ease))

    return SrsUpdate(
        ease=new_ease,
        interval_days=new_interval,
        due_at=now + timedelta(days=new_interval),
        last_score=score,
    )
