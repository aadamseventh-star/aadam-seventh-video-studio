from dataclasses import replace
from datetime import UTC, datetime, timedelta

import pytest

from backend.core.config import OperatingMode as M
from backend.domain.content_state import ContentStatus
from publishing.policy import (
    AccountState,
    ContentReadiness,
    PublishAction,
    RuntimeControls,
    evaluate_publish,
)

NOW = datetime(2026, 12, 9, 7, 0, tzinfo=UTC)
SCOPES = frozenset({"publish", "insights", "basic"})

CONTROLS = RuntimeControls(
    selected_mode=M.AUTONOMOUS,
    mode_ceiling=M.AUTONOMOUS,
    autonomous_activated_at=NOW - timedelta(days=1),
    kill_switch_engaged=False,
    publishing_paused=False,
    automation_running=True,
)
CONTENT = ContentReadiness(
    content_key="2026-12-09-science-001",
    status=ContentStatus.SCHEDULED,
    qc_passed=True,
    fact_check_passed=True,
    licences_complete=True,
    caption_valid=True,
    duplicate_check_passed=True,
    already_published=False,
    media_url="https://media.example.com/reels/abc.mp4",
)
ACCOUNT = AccountState(
    connected=True,
    token_expires_at=NOW + timedelta(days=30),
    granted_scopes=SCOPES,
    required_scopes=SCOPES,
    quota_usage=3,
    quota_total=50,
)


def test_all_green_publishes():
    d = evaluate_publish(CONTROLS, CONTENT, ACCOUNT, NOW)
    assert d.action is PublishAction.PUBLISH and d.allowed and d.reasons == ()


@pytest.mark.parametrize("mode", [M.DEVELOPMENT, M.TEST])
def test_non_autonomous_modes_hold(mode):
    d = evaluate_publish(replace(CONTROLS, selected_mode=mode), CONTENT, ACCOUNT, NOW)
    assert d.action is PublishAction.HOLD and not d.allowed


def test_ceiling_overrides_owner_selection():
    d = evaluate_publish(replace(CONTROLS, mode_ceiling=M.TEST), CONTENT, ACCOUNT, NOW)
    assert d.action is PublishAction.HOLD
    assert any("effective mode is 'test'" in r for r in d.reasons)


def test_autonomous_requires_owner_activation():
    d = evaluate_publish(replace(CONTROLS, autonomous_activated_at=None), CONTENT, ACCOUNT, NOW)
    assert d.action is PublishAction.HOLD
    assert "autonomous mode not activated by the owner" in d.reasons


@pytest.mark.parametrize(
    ("field", "value", "reason"),
    [
        ("kill_switch_engaged", True, "kill switch engaged"),
        ("publishing_paused", True, "publishing paused"),
        ("automation_running", False, "automation stopped"),
    ],
)
def test_controls_hold(field, value, reason):
    d = evaluate_publish(replace(CONTROLS, **{field: value}), CONTENT, ACCOUNT, NOW)
    assert d.action is PublishAction.HOLD and reason in d.reasons


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("qc_passed", False),
        ("fact_check_passed", False),
        ("licences_complete", False),
        ("caption_valid", False),
        ("duplicate_check_passed", False),
        ("already_published", True),
        ("media_url", None),
        ("media_url", "http://insecure.example.com/a.mp4"),
        ("status", ContentStatus.QC_FAILED),
        ("status", ContentStatus.HELD),
    ],
)
def test_content_problems_block(field, value):
    d = evaluate_publish(CONTROLS, replace(CONTENT, **{field: value}), ACCOUNT, NOW)
    assert d.action is PublishAction.BLOCK and len(d.reasons) == 1


@pytest.mark.parametrize(
    ("changes", "reason_fragment"),
    [
        ({"connected": False}, "not connected"),
        ({"token_expires_at": NOW}, "token expired"),
        ({"granted_scopes": frozenset({"basic"})}, "missing permissions: insights, publish"),
        ({"quota_usage": None}, "quota unknown"),
        ({"quota_total": None}, "quota unknown"),
        ({"quota_usage": 50}, "quota exhausted"),
    ],
)
def test_account_problems_block(changes, reason_fragment):
    d = evaluate_publish(CONTROLS, CONTENT, replace(ACCOUNT, **changes), NOW)
    assert d.action is PublishAction.BLOCK
    assert any(reason_fragment in r for r in d.reasons)


def test_block_beats_hold_and_reports_everything():
    d = evaluate_publish(
        replace(CONTROLS, kill_switch_engaged=True, selected_mode=M.TEST),
        replace(CONTENT, qc_passed=False),
        replace(ACCOUNT, quota_usage=None),
        NOW,
    )
    assert d.action is PublishAction.BLOCK
    assert len(d.reasons) == 4


def test_naive_datetime_rejected():
    with pytest.raises(ValueError):
        evaluate_publish(CONTROLS, CONTENT, ACCOUNT, datetime(2026, 12, 9))
