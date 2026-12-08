import pytest
from pydantic import ValidationError

from backend.domain.pillars import PillarConfig, load_pillars


def test_shipped_config_has_five_pillars():
    cfg = load_pillars()
    assert [p.key for p in cfg.pillars] == [
        "science", "ai_tech", "economics", "engineering_history", "psychology",
    ]
    for p in cfg.pillars:
        assert len(p.sub_topics) == 6


def test_enabled_filter():
    cfg = load_pillars()
    assert len(cfg.enabled(None)) == 5
    assert [p.key for p in cfg.enabled({"science", "psychology"})] == ["science", "psychology"]
    with pytest.raises(KeyError):
        cfg.enabled({"cooking"})


def test_duplicate_keys_rejected():
    base = load_pillars().model_dump()
    base["pillars"].append(base["pillars"][0])
    with pytest.raises(ValidationError):
        PillarConfig.model_validate(base)
