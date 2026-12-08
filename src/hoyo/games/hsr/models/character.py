"""Shared, locally owned character types adapted from the pinned Enka baseline."""

from typing import Literal

from ...._vendor.enka_hsr.character import (
    Character,
    Eidolon,
    LightCone,
    NativeProperty,
    NativeSkill,
    Relic,
    RelicSubAffix,
    ServantDetail,
    Stat,
    Trace,
)
from ...._vendor.enka_hsr.icon import CharacterIcon, LightConeIcon
from ...._vendor.enka_hsr.player import Player, PlayerStats
from ....core.models import Model
from ..enums import Element, Path


class LightConeSummary(Model):
    """Compact equipment; metadata-dependent fields can be absent in best-effort mode."""

    name: str | None
    rarity: Literal[3, 4, 5] | None
    path: Path | None
    icon: str | None
    level: int


class CharacterSummary(Model):
    """Roster entry for choosing a build, without relics, traces or calculated stats."""

    id: int
    icon: str | None
    rarity: Literal[4, 5] | None
    path: Path | None
    element: Element | None
    level: int
    name: str | None
    light_cone: LightConeSummary | None = None


__all__ = [
    "Character",
    "CharacterSummary",
    "LightConeSummary",
    "Eidolon",
    "LightCone",
    "Relic",
    "RelicSubAffix",
    "Stat",
    "Trace",
    "CharacterIcon",
    "LightConeIcon",
    "Player",
    "PlayerStats",
    "NativeProperty",
    "NativeSkill",
    "ServantDetail",
]
