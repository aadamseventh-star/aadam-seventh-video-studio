"""Publish gate: the single decision point for whether a Reel may be sent to Instagram.

Pure function, no I/O. Callers gather the facts (from Postgres, Redis and the Graph API's
``content_publishing_limit`` response) and must call :func:`evaluate_publish` immediately before *each*
Graph API write. Every failing condition is reported so the dashboard can explain a hold.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum

from backend.core.config import OperatingMode, effective_mode
from backend.domain.content_state import ContentStatus


class PublishAction(StrEnum):
    PUBLISH = "publish"  # all gates pass, AUTONOMOUS mode
    HOLD = "hold"  # content is fine but mode/controls do not allow automatic publishing
    BLOCK = "block"  # content or account is not fit to publish


@dataclass(frozen=True)
class RuntimeControls:
    selected_mode: OperatingMode
    mode_ceiling: OperatingMode
    autonomous_activated_at: datetime | None
    kill_switch_engaged: bool
    publishing_paused: bool
    automation_running: bool


@dataclass(frozen=True)
class ContentReadiness:
    content_key: str
    status: ContentStatus
    qc_passed: bool
    fact_check_passed: bool
    licences_complete: bool
    caption_valid: bool
    duplicate_check_passed: bool
    already_published: bool
    media_url: str | None


@dataclass(frozen=True)
class AccountState:
    connected: bool
    token_expires_at: datetime | None
    granted_scopes: frozenset[str]
    required_scopes: frozenset[str]
    # From the API's content_publishing_limit response. None = unknown, which blocks publishing.
    quota_usage: int | None
    quota_total: int | None


@dataclass(frozen=True)
class PublishDecision:
    action: PublishAction
    reasons: tuple[str, ...] = field(default_factory=tuple)

    @property
    def allowed(self) -> bool:
        return self.action is PublishAction.PUBLISH


def _content_reasons(c: ContentReadiness) -> list[str]:
    reasons: list[str] = []
    if c.already_published:
        reasons.append("content already published (idempotency)")
    if c.status is not ContentStatus.SCHEDULED:
        reasons.append(f"content status is '{c.status.value}', expected 'scheduled'")
    if not c.qc_passed:
        reasons.append("quality control not passed")
    if not c.fact_check_passed:
        reasons.append("fact-check not passed")
    if not c.licences_complete:
        reasons.append("asset licence records incomplete")
    if not c.caption_valid:
        reasons.append("caption failed validation")
    if not c.duplicate_check_passed:
        reasons.append("duplicate-content check failed")
    if not c.media_url or not c.media_url.startswith("https://"):
        reasons.append("media URL missing or not HTTPS")
    return reasons


def _account_reasons(a: AccountState, now: datetime) -> list[str]:
    reasons: list[str] = []
    if not a.connected:
        reasons.append("Instagram account not connected")
    if a.token_expires_at is not None and a.token_expires_at <= now:
        reasons.append("access token expired")
    missing = a.required_scopes - a.granted_scopes
    if missing:
        reasons.append(f"missing permissions: {', '.join(sorted(missing))}")
    if a.quota_usage is None or a.quota_total is None:
        reasons.append("publishing quota unknown (content_publishing_limit not read)")
    elif a.quota_usage >= a.quota_total:
        reasons.append("publishing quota exhausted")
    return reasons


def _control_reasons(ctrl: RuntimeControls) -> list[str]:
    reasons: list[str] = []
    mode = effective_mode(ctrl.selected_mode, ctrl.mode_ceiling)
    if ctrl.kill_switch_engaged:
        reasons.append("kill switch engaged")
    if ctrl.publishing_paused:
        reasons.append("publishing paused")
    if not ctrl.automation_running:
        reasons.append("automation stopped")
    if mode is not OperatingMode.AUTONOMOUS:
        reasons.append(f"effective mode is '{mode.value}'; live publishing requires 'autonomous'")
    elif ctrl.autonomous_activated_at is None:
        reasons.append("autonomous mode not activated by the owner")
    return reasons


def evaluate_publish(
    controls: RuntimeControls,
    content: ContentReadiness,
    account: AccountState,
    now: datetime,
) -> PublishDecision:
    """Return PUBLISH only if every content, account and control condition holds.

    BLOCK takes precedence over HOLD: if the content or account is unfit, the item must not be released
    even if controls later change. HOLD means "fit to publish, but not automatically right now".
    """
    if now.tzinfo is None:
        raise ValueError("now must be timezone-aware")

    blocking = _content_reasons(content) + _account_reasons(account, now)
    holding = _control_reasons(controls)

    if blocking:
        return PublishDecision(PublishAction.BLOCK, tuple(blocking + holding))
    if holding:
        return PublishDecision(PublishAction.HOLD, tuple(holding))
    return PublishDecision(PublishAction.PUBLISH)
