"""Spend guard: decides whether a paid provider call may start.

This is the pure decision half of the cost-control protocol (estimate → reserve → call → commit/release,
see docs/ARCHITECTURE.md §14). It refuses by default: no configured limit means no spending.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal

ZERO = Decimal("0")


@dataclass(frozen=True)
class SpendRequest:
    provider: str
    estimated_cost_usd: Decimal
    content_id: str | None = None  # None for non-video spend (e.g. weekly analysis)


@dataclass(frozen=True)
class BudgetState:
    monthly_limit_usd: Decimal | None
    per_video_limit_usd: Decimal | None
    month_committed_usd: Decimal = ZERO
    month_reserved_usd: Decimal = ZERO
    video_spent_usd: Decimal = ZERO  # committed + reserved for this content item
    provider_credentials_configured: bool = False
    kill_switch_engaged: bool = False


@dataclass(frozen=True)
class SpendDecision:
    allowed: bool
    reasons: tuple[str, ...] = field(default_factory=tuple)


def evaluate_spend(request: SpendRequest, budget: BudgetState) -> SpendDecision:
    reasons: list[str] = []

    if request.estimated_cost_usd < ZERO:
        reasons.append("estimated cost is negative")
    if budget.kill_switch_engaged:
        reasons.append("kill switch engaged")
    if not budget.provider_credentials_configured:
        reasons.append(f"no credentials configured for provider '{request.provider}'")
    if budget.monthly_limit_usd is None:
        reasons.append("no monthly spending limit configured")
    elif (
        budget.month_committed_usd + budget.month_reserved_usd + request.estimated_cost_usd
        > budget.monthly_limit_usd
    ):
        reasons.append("monthly spending limit would be exceeded")

    if request.content_id is not None:
        if budget.per_video_limit_usd is None:
            reasons.append("no per-video spending limit configured")
        elif budget.video_spent_usd + request.estimated_cost_usd > budget.per_video_limit_usd:
            reasons.append("per-video spending limit would be exceeded")

    return SpendDecision(allowed=not reasons, reasons=tuple(reasons))
