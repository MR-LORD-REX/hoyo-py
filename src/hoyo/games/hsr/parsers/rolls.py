"""Join reported roll counts and native preference metadata without inferring values."""

from __future__ import annotations

from collections import Counter
from collections.abc import Mapping
from typing import Any

from ....core.errors import MissingAssetError, ResponseValidationError
from ....core.models import AssetPolicy, Issue
from ..assets.store import AssetStore
from ..enums import StatType
from ..models.character import Character, PreferredStats

_SUBSTAT_ALIASES = {
    StatType.CRIT_RATE_BASE: StatType.CRIT_RATE,
    StatType.CRIT_DMG_BASE: StatType.CRIT_DMG,
    StatType.EFFECT_HIT_RATE_BASE: StatType.EFFECT_HIT_RATE,
    StatType.EFFECT_RES_BASE: StatType.EFFECT_RES,
    StatType.BREAK_EFFECT_BASE: StatType.BREAK_EFFECT,
}


def canonical_substat_type(kind: StatType | str) -> StatType | str:
    """Normalize the five contribution aliases, retaining flat/ratio distinctions."""
    try:
        known = StatType(kind)
    except ValueError:
        return kind
    return _SUBSTAT_ALIASES.get(known, known)


def apply_native_preferences(
    character: Character,
    rawconfig: Mapping[str, Any] | None,
    property_types: Mapping[int, StatType | str],
    policy: AssetPolicy = AssetPolicy.STRICT,
) -> None:
    """Preserve the native selection and count initial rolls as well as upgrades."""
    character.preferred_stats = None
    if rawconfig is None:
        return
    if not isinstance(rawconfig, Mapping):
        raise ResponseValidationError(
            "Unsupported relic preference metadata.", endpoint="avatar/info"
        )

    def map_ids(values: Any) -> list[StatType | str]:
        if not isinstance(values, list):
            raise ResponseValidationError(
                "Unsupported relic preference list.", endpoint="avatar/info"
            )
        result: list[StatType | str] = []
        for value in values:
            try:
                if isinstance(value, bool) or not isinstance(value, (int, str)):
                    raise ValueError
                identifier = int(value)
            except ValueError:
                raise ResponseValidationError(
                    "Unsupported preferred property identifier.", endpoint="avatar/info"
                ) from None
            kind = property_types.get(identifier)
            if kind is None:
                if policy == AssetPolicy.STRICT:
                    raise MissingAssetError("property_mapping", str(identifier), "builtin-1")
                kind = f"hoyolab:{identifier}"
                issue = Issue(
                    code="unknown_properties",
                    message=f"Unmapped preferred property: {identifier}.",
                    endpoint="avatar/info",
                )
                if issue not in character.issues:
                    character.issues.append(issue)
                if "preferred_stats.property_mapping" not in character.missing_fields:
                    character.missing_fields.append("preferred_stats.property_mapping")
            canonical = canonical_substat_type(kind)
            if canonical not in result:
                result.append(canonical)
        return result

    recommended = map_ids(rawconfig.get("recommend_relic_properties", []))
    custom = map_ids(rawconfig.get("custom_relic_properties", []))
    valid = rawconfig.get("is_custom_property_valid", False)
    if not isinstance(valid, bool):
        raise ResponseValidationError("Unsupported custom preference flag.", endpoint="avatar/info")
    selected = custom if valid else recommended
    observations: dict[StatType | str, list[int | None]] = {}
    for relic in character.relics:
        for stat in relic.sub_stats:
            kind = canonical_substat_type(stat.type)
            count = stat.roll_count
            if (
                isinstance(count, bool)
                or count is not None
                and (not isinstance(count, int) or count < 0)
            ):
                count = None
            observations.setdefault(kind, []).append(count)
    counts: dict[StatType | str, int | None] = {}
    for kind in selected:
        values = observations.get(kind, [])
        counts[kind] = (
            None
            if any(value is None for value in values)
            else sum(value for value in values if value is not None)
        )
    total = (
        None
        if any(value is None for value in counts.values())
        else sum(value for value in counts.values() if value is not None)
    )
    character.preferred_stats = PreferredStats(
        recommended=recommended,
        custom=custom,
        is_custom_valid=valid,
        selected=list(selected),
        source="custom" if valid else "recommended",
        counts=counts,
        total=total,
    )


def attach_enka_roll_counts(character: Character, assets: AssetStore | None) -> None:
    """Match Enka affix counts to substats by metadata property, never list order.

    Missing legacy metadata or an ambiguous match leaves counts unavailable and
    does not turn an otherwise accepted build into an asset failure.
    """
    for relic in character.relics:
        for stat in relic.sub_stats:
            stat.roll_count = None
        if assets is None or not relic.sub_affix_list:
            continue
        try:
            item = assets.lookup("relic", relic.id)
            group = assets.lookup("promotions", "relic")["subAffix"][str(item["SubAffixGroup"])]
        except (MissingAssetError, KeyError, TypeError):
            continue
        if not isinstance(group, dict):
            continue
        by_type: dict[StatType | str, int | None] = {}
        for affix in relic.sub_affix_list:
            row = group.get(str(affix.id))
            if not isinstance(row, dict) or not isinstance(row.get("Property"), str):
                continue
            kind = canonical_substat_type(row["Property"])
            count = affix.cnt
            if (
                kind in by_type
                or isinstance(count, bool)
                or not isinstance(count, int)
                or count < 0
            ):
                by_type[kind] = None
            else:
                by_type[kind] = count
        stat_types = Counter(canonical_substat_type(stat.type) for stat in relic.sub_stats)
        for stat in relic.sub_stats:
            kind = canonical_substat_type(stat.type)
            if stat_types[kind] == 1:
                stat.roll_count = by_type.get(kind)
