"""Shared, locally owned character types adapted from the pinned Enka baseline."""

from typing import Literal

from ...._vendor.enka_hsr.character import (
    Character,
    Eidolon,
    EquippedRelicSet,
    LightCone,
    NativeProperty,
    NativeSkill,
    PreferredStats,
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
    """Compact equipped light cone for a roster entry.

    Attributes:
        name: Localized light-cone name; may be None if metadata is unavailable.
        rarity: Light-cone rarity, or None when best-effort parsing lacks metadata.
        path: Light-cone Path, or None when best-effort parsing lacks metadata.
        icon: Image URL supplied or derived by the provider, if available.
        level: Current light-cone level.
    """

    name: str | None
    rarity: Literal[3, 4, 5] | None
    path: Path | None
    icon: str | None
    level: int


class CharacterSummary(Model):
    """Compact roster entry for selecting a detailed character build.

    This model contains no relics, traces, or calculated combat statistics.

    Attributes:
        id: Exact character or character-form ID accepted by single-character methods.
        icon: Character image URL, if supplied by the provider.
        rarity: Character rarity, or None if best-effort metadata is missing.
        path: Character Path, or None if best-effort metadata is missing.
        element: Character Element, or None if best-effort metadata is missing.
        level: Current character level.
        name: Localized character name, if available.
        light_cone: Equipped cone summary, or None when no cone is equipped.
    """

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
    "EquippedRelicSet",
    "PreferredStats",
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
