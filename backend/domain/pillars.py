"""Content pillar taxonomy, loaded and validated from ``config/pillars.yaml``."""

from __future__ import annotations

from pathlib import Path

import yaml
from pydantic import BaseModel, Field, field_validator, model_validator

DEFAULT_PILLARS_PATH = Path(__file__).resolve().parents[2] / "config" / "pillars.yaml"


class EditorialIdentity(BaseModel):
    name: str
    promise: str
    tone: str


class Pillar(BaseModel):
    key: str = Field(pattern=r"^[a-z][a-z0-9_]*$")
    name: str
    max_per_day: int = Field(ge=1, le=10)
    voice: str
    sub_topics: list[str] = Field(min_length=1)

    @field_validator("sub_topics")
    @classmethod
    def _unique_sub_topics(cls, value: list[str]) -> list[str]:
        if len({s.casefold() for s in value}) != len(value):
            raise ValueError("duplicate sub-topic")
        return value


class PillarConfig(BaseModel):
    editorial_identity: EditorialIdentity
    pillars: list[Pillar] = Field(min_length=1)

    @model_validator(mode="after")
    def _unique_keys(self) -> PillarConfig:
        keys = [p.key for p in self.pillars]
        if len(set(keys)) != len(keys):
            raise ValueError("duplicate pillar key")
        return self

    def get(self, key: str) -> Pillar:
        for pillar in self.pillars:
            if pillar.key == key:
                return pillar
        raise KeyError(key)

    def enabled(self, enabled_keys: set[str] | None) -> list[Pillar]:
        """Pillars to plan from. ``None`` means all are enabled."""
        if enabled_keys is None:
            return list(self.pillars)
        unknown = enabled_keys - {p.key for p in self.pillars}
        if unknown:
            raise KeyError(f"unknown pillar keys: {sorted(unknown)}")
        return [p for p in self.pillars if p.key in enabled_keys]


def load_pillars(path: Path = DEFAULT_PILLARS_PATH) -> PillarConfig:
    with path.open(encoding="utf-8") as fh:
        return PillarConfig.model_validate(yaml.safe_load(fh))
