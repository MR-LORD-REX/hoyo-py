"""Infer native promotion phases from levels and displayed base statistics."""

from __future__ import annotations

import math
from decimal import Decimal
from typing import Literal, cast

from ....core.errors import MissingAssetError
from ..assets.store import AssetStore
from ..enums import StatType
from ..models.character import LightCone, Stat

ASCENSION_BREAKPOINTS = (20, 30, 40, 50, 60, 70)
Phase = Literal[0, 1, 2, 3, 4, 5, 6]


def ascension_for_level(level: int) -> Phase:
    if isinstance(level, bool) or not isinstance(level, int) or not 1 <= level <= 80:
        raise ValueError("Unsupported character or light-cone level")
    return cast(Phase, sum(level > breakpoint for breakpoint in ASCENSION_BREAKPOINTS))


def _phases(level: int) -> tuple[Phase, ...]:
    phase = ascension_for_level(level)
    return (phase, cast(Phase, phase + 1)) if level in ASCENSION_BREAKPOINTS else (phase,)


def _base_stats(
    assets: AssetStore,
    kind: Literal["avatar", "equipment"],
    identifier: int,
    level: int,
    phase: int,
) -> tuple[Decimal, Decimal, Decimal]:
    try:
        promotion = assets.lookup("promotions", kind)[str(identifier)][str(phase)]
        fields = (
            ("HPBase", "AttackBase", "DefenceBase")
            if kind == "avatar"
            else ("BaseHP", "BaseAttack", "BaseDefence")
        )
        values = []
        for base_key, growth_key in zip(fields, ("HPAdd", "AttackAdd", "DefenceAdd"), strict=True):
            base, growth = promotion[base_key], promotion[growth_key]
            if not all(
                isinstance(value, (int, float))
                and not isinstance(value, bool)
                and math.isfinite(value)
                and value >= 0
                for value in (base, growth)
            ):
                raise ValueError("Invalid promotion metadata")
            value = Decimal(str(base)) + Decimal(str(growth)) * (level - 1)
            if not math.isfinite(float(value)):
                raise ValueError("Invalid calculated base stat")
            values.append(value)
        return values[0], values[1], values[2]
    except (MissingAssetError, KeyError, TypeError, ValueError, OverflowError):
        raise MissingAssetError(
            f"promotions.{kind}", f"{identifier}:{phase}", assets.version
        ) from None


def match_ascensions(
    identifier: int,
    level: int,
    cone: LightCone | None,
    stats: list[Stat],
    assets: AssetStore,
) -> tuple[Phase, Phase | None] | None:
    """Accept only a unique joint phase match across all three native integer bases."""
    bases = {stat.type: stat.base_value for stat in stats}
    observed = [bases.get(kind) for kind in (StatType.MAX_HP, StatType.ATK, StatType.DEF)]
    if any(
        value is None or not math.isfinite(value) or value < 0 or not value.is_integer()
        for value in observed
    ):
        return None
    character_candidates = [
        (candidate, _base_stats(assets, "avatar", identifier, level, candidate))
        for candidate in _phases(level)
    ]
    cone_candidates: list[tuple[Phase | None, tuple[Decimal, Decimal, Decimal]]]
    if cone is None:
        cone_candidates = [(None, (Decimal(0), Decimal(0), Decimal(0)))]
    else:
        cone_candidates = [
            (candidate, _base_stats(assets, "equipment", cone.id, cone.level, candidate))
            for candidate in _phases(cone.level)
        ]
    matches = [
        (character_phase, cone_phase)
        for character_phase, character_bases in character_candidates
        for cone_phase, cone_bases in cone_candidates
        if all(
            math.floor(character_base + cone_base) == displayed
            for character_base, cone_base, displayed in zip(
                character_bases, cone_bases, observed, strict=True
            )
        )
    ]
    return matches[0] if len(matches) == 1 else None
