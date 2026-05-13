import pytest

from llc.state import LearnerState


@pytest.fixture
def empty_state() -> LearnerState:
    return LearnerState(
        messages=[],
        user_id="test-user",
        target_language="es",
        cefr_level="A1",
    )
