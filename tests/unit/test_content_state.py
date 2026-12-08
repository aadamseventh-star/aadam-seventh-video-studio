import pytest

from backend.domain.content_state import (
    ALLOWED_TRANSITIONS,
    TERMINAL_STATES,
    InvalidTransitionError,
    assert_transition,
    can_transition,
)
from backend.domain.content_state import (
    ContentStatus as S,
)

HAPPY_PATH = [
    S.PLANNED, S.RESEARCHING, S.FACT_CHECKING, S.SCRIPTING, S.PRODUCING, S.ASSEMBLING,
    S.QUALITY_CHECK, S.QC_PASSED, S.SCHEDULED, S.PUBLISHING, S.PUBLISHED,
]


def test_happy_path_is_valid():
    for current, target in zip(HAPPY_PATH, HAPPY_PATH[1:], strict=False):
        assert_transition(current, target)


@pytest.mark.parametrize(
    ("current", "target"),
    [
        (S.SCRIPTING, S.PUBLISHED),
        (S.QC_FAILED, S.SCHEDULED),     # failed QC can never be scheduled directly
        (S.QC_FAILED, S.PUBLISHING),
        (S.PRODUCING, S.QC_PASSED),     # QC cannot be skipped
        (S.PLANNED, S.SCRIPTING),       # fact-check cannot be skipped
        (S.PUBLISHED, S.PUBLISHING),    # no republishing
        (S.PUBLISHED, S.CANCELLED),
    ],
)
def test_forbidden_transitions(current, target):
    assert not can_transition(current, target)
    with pytest.raises(InvalidTransitionError):
        assert_transition(current, target)


def test_terminal_states_have_no_exits():
    for state in TERMINAL_STATES:
        assert ALLOWED_TRANSITIONS[state] == frozenset()


def test_every_non_terminal_state_can_be_cancelled():
    for state in S:
        if state not in TERMINAL_STATES:
            assert can_transition(state, S.CANCELLED)


def test_only_publishing_reaches_published():
    sources = {s for s, targets in ALLOWED_TRANSITIONS.items() if S.PUBLISHED in targets}
    assert sources == {S.PUBLISHING}


def test_only_qc_check_reaches_qc_passed():
    sources = {s for s, targets in ALLOWED_TRANSITIONS.items() if S.QC_PASSED in targets}
    assert sources == {S.QUALITY_CHECK}
