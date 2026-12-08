"""Lifecycle state machine for a Reel (``content_items.status``).

Every status change in the system goes through :func:`assert_transition`, so an item can never jump from,
say, ``scripting`` straight to ``published``. See docs/ARCHITECTURE.md §5 for the diagram.
"""

from __future__ import annotations

from enum import StrEnum


class ContentStatus(StrEnum):
    PLANNED = "planned"
    RESEARCHING = "researching"
    FACT_CHECKING = "fact_checking"
    SCRIPTING = "scripting"
    PRODUCING = "producing"
    ASSEMBLING = "assembling"
    QUALITY_CHECK = "quality_check"
    QC_PASSED = "qc_passed"
    QC_FAILED = "qc_failed"
    PRODUCTION_FAILED = "production_failed"
    HELD = "held"
    SCHEDULED = "scheduled"
    PUBLISHING = "publishing"
    PUBLISHED = "published"
    PUBLISH_FAILED = "publish_failed"
    REJECTED = "rejected"
    CANCELLED = "cancelled"


S = ContentStatus

TERMINAL_STATES: frozenset[ContentStatus] = frozenset({S.PUBLISHED, S.REJECTED, S.CANCELLED})

_FORWARD: dict[ContentStatus, frozenset[ContentStatus]] = {
    S.PLANNED: frozenset({S.RESEARCHING}),
    S.RESEARCHING: frozenset({S.FACT_CHECKING}),
    S.FACT_CHECKING: frozenset({S.SCRIPTING, S.REJECTED}),
    S.SCRIPTING: frozenset({S.PRODUCING}),
    S.PRODUCING: frozenset({S.ASSEMBLING, S.PRODUCTION_FAILED}),
    S.ASSEMBLING: frozenset({S.QUALITY_CHECK, S.PRODUCTION_FAILED}),
    S.QUALITY_CHECK: frozenset({S.QC_PASSED, S.QC_FAILED}),
    S.QC_FAILED: frozenset({S.PRODUCING}),
    S.PRODUCTION_FAILED: frozenset({S.PRODUCING}),
    S.QC_PASSED: frozenset({S.HELD, S.SCHEDULED}),
    S.HELD: frozenset({S.SCHEDULED}),
    S.SCHEDULED: frozenset({S.PUBLISHING, S.HELD}),
    S.PUBLISHING: frozenset({S.PUBLISHED, S.PUBLISH_FAILED}),
    S.PUBLISH_FAILED: frozenset({S.SCHEDULED}),
}

# Any non-terminal item may be cancelled (owner action or kill switch).
ALLOWED_TRANSITIONS: dict[ContentStatus, frozenset[ContentStatus]] = {
    status: (_FORWARD.get(status, frozenset()) | ({S.CANCELLED} if status not in TERMINAL_STATES else set()))
    for status in ContentStatus
}


class InvalidTransitionError(ValueError):
    def __init__(self, current: ContentStatus, target: ContentStatus) -> None:
        super().__init__(f"invalid content transition: {current.value} -> {target.value}")
        self.current = current
        self.target = target


def can_transition(current: ContentStatus, target: ContentStatus) -> bool:
    return target in ALLOWED_TRANSITIONS[current]


def assert_transition(current: ContentStatus, target: ContentStatus) -> None:
    if not can_transition(current, target):
        raise InvalidTransitionError(current, target)
