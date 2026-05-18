from datetime import datetime, timedelta

from llc.agents.srs import EASE_DEFAULT, EASE_MAX, EASE_MIN, update_srs


def _fixed_now() -> datetime:
    return datetime(2026, 1, 1, 12, 0, 0)


def test_perfect_score_grows_interval_and_ease():
    out = update_srs(
        current_ease=EASE_DEFAULT,
        current_interval_days=2,
        score=1.0,
        now=_fixed_now(),
    )
    assert out.interval_days > 2
    assert out.ease > EASE_DEFAULT
    assert out.due_at == _fixed_now() + timedelta(days=out.interval_days)


def test_fail_score_resets_interval_and_lowers_ease():
    out = update_srs(
        current_ease=EASE_DEFAULT,
        current_interval_days=10,
        score=0.3,
        now=_fixed_now(),
    )
    assert out.interval_days == 1
    assert out.ease < EASE_DEFAULT
    assert out.ease >= EASE_MIN


def test_partial_score_keeps_ease():
    out = update_srs(
        current_ease=EASE_DEFAULT,
        current_interval_days=5,
        score=0.66,
        now=_fixed_now(),
    )
    assert out.ease == EASE_DEFAULT


def test_ease_clamped_to_max():
    out = update_srs(
        current_ease=EASE_MAX,
        current_interval_days=10,
        score=1.0,
        now=_fixed_now(),
    )
    assert out.ease == EASE_MAX


def test_ease_clamped_to_min():
    out = update_srs(
        current_ease=EASE_MIN,
        current_interval_days=10,
        score=0.0,
        now=_fixed_now(),
    )
    assert out.ease == EASE_MIN


def test_score_clamped_into_unit_interval():
    out = update_srs(
        current_ease=EASE_DEFAULT,
        current_interval_days=5,
        score=2.5,
        now=_fixed_now(),
    )
    assert 0.0 <= out.last_score <= 1.0
