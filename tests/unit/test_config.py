from decimal import Decimal

import pytest
from pydantic import ValidationError

from backend.core.config import OperatingMode, Settings, effective_mode


def make(**kwargs):
    # _env_file=None isolates tests from any developer .env file
    return Settings(_env_file=None, **kwargs)


def test_safe_defaults():
    s = make()
    assert s.operating_mode_ceiling is OperatingMode.DEVELOPMENT
    assert s.monthly_budget_usd is None
    assert s.per_video_budget_usd is None
    assert s.default_timezone == "Asia/Kolkata"
    assert s.default_daily_reel_target == 5
    assert s.anthropic_default_model == "claude-opus-5-5"
    assert not s.meta_configured
    assert not s.storage_configured


@pytest.mark.parametrize(
    ("selected", "ceiling", "expected"),
    [
        (OperatingMode.AUTONOMOUS, OperatingMode.DEVELOPMENT, OperatingMode.DEVELOPMENT),
        (OperatingMode.AUTONOMOUS, OperatingMode.TEST, OperatingMode.TEST),
        (OperatingMode.TEST, OperatingMode.AUTONOMOUS, OperatingMode.TEST),
        (OperatingMode.AUTONOMOUS, OperatingMode.AUTONOMOUS, OperatingMode.AUTONOMOUS),
        (OperatingMode.DEVELOPMENT, OperatingMode.AUTONOMOUS, OperatingMode.DEVELOPMENT),
    ],
)
def test_effective_mode_is_least_permissive(selected, ceiling, expected):
    assert effective_mode(selected, ceiling) is expected


def test_invalid_timezone_rejected():
    with pytest.raises(ValidationError):
        make(default_timezone="Mars/Olympus_Mons")


def test_timezone_change_accepted():
    assert make(default_timezone="Europe/London").default_timezone == "Europe/London"


def test_media_url_must_be_https():
    with pytest.raises(ValidationError):
        make(media_public_base_url="http://media.example.com")


def test_daily_target_cannot_exceed_max():
    with pytest.raises(ValidationError):
        make(default_daily_reel_target=11, max_daily_reel_target=10)


def test_negative_budget_rejected():
    with pytest.raises(ValidationError):
        make(monthly_budget_usd=Decimal("-1"))


def test_production_requires_real_secrets():
    with pytest.raises(ValidationError, match="SECRET_KEY"):
        make(app_env="production")
    with pytest.raises(ValidationError, match="TOKEN_ENCRYPTION_KEY"):
        make(app_env="production", secret_key="x" * 40)
    ok = make(app_env="production", secret_key="x" * 40, token_encryption_key="k" * 44)
    assert ok.app_env == "production"


def test_env_variables_are_read(monkeypatch):
    monkeypatch.setenv("OPERATING_MODE_CEILING", "test")
    monkeypatch.setenv("MONTHLY_BUDGET_USD", "250.50")
    s = make()
    assert s.operating_mode_ceiling is OperatingMode.TEST
    assert s.monthly_budget_usd == Decimal("250.50")
