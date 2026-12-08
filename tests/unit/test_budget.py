from decimal import Decimal as D

from backend.domain.budget import BudgetState, SpendRequest, evaluate_spend


def ok_budget(**overrides):
    values = dict(
        monthly_limit_usd=D("100"),
        per_video_limit_usd=D("5"),
        month_committed_usd=D("40"),
        month_reserved_usd=D("10"),
        video_spent_usd=D("1"),
        provider_credentials_configured=True,
        kill_switch_engaged=False,
    )
    values.update(overrides)
    return BudgetState(**values)


REQ = SpendRequest(provider="tts", estimated_cost_usd=D("2"), content_id="c1")


def test_allowed_within_limits():
    assert evaluate_spend(REQ, ok_budget()).allowed


def test_refused_by_default_without_limits_or_credentials():
    d = evaluate_spend(REQ, BudgetState(monthly_limit_usd=None, per_video_limit_usd=None))
    assert not d.allowed
    assert "no monthly spending limit configured" in d.reasons
    assert "no per-video spending limit configured" in d.reasons
    assert any("no credentials" in r for r in d.reasons)


def test_monthly_limit_counts_reservations():
    d = evaluate_spend(REQ, ok_budget(month_committed_usd=D("89"), month_reserved_usd=D("10")))
    assert not d.allowed
    assert "monthly spending limit would be exceeded" in d.reasons


def test_exactly_at_limit_is_allowed():
    assert evaluate_spend(REQ, ok_budget(month_committed_usd=D("88"), month_reserved_usd=D("10"))).allowed


def test_per_video_limit():
    d = evaluate_spend(REQ, ok_budget(video_spent_usd=D("4")))
    assert d.reasons == ("per-video spending limit would be exceeded",)


def test_non_video_spend_ignores_per_video_limit():
    req = SpendRequest(provider="anthropic", estimated_cost_usd=D("2"))
    assert evaluate_spend(req, ok_budget(per_video_limit_usd=None)).allowed


def test_kill_switch_blocks_spend():
    d = evaluate_spend(REQ, ok_budget(kill_switch_engaged=True))
    assert not d.allowed and "kill switch engaged" in d.reasons
