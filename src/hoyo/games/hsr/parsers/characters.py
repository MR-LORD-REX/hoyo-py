"""Native HoYoLAB data and raw Enka builds normalized into the same owned models."""

from __future__ import annotations

import copy
from decimal import Decimal, InvalidOperation
from typing import Any

from pydantic import ValidationError

from ...._vendor.enka_hsr.enrichment import EnkaEnrichment
from ....core.errors import MissingAssetError, RecordUnavailableError, ResponseValidationError
from ....core.locale import Language
from ....core.models import AssetPolicy, IconSources, Issue, ResponseMeta
from ..assets.store import AssetStore
from ..enums import Element, Path, StatType, TraceType
from ..models.character import (
    Character,
    Eidolon,
    LightCone,
    LightConeIcon,
    Player,
    Relic,
    Stat,
    Trace,
)
from ..models.showcase import EnkaShowcase, OwnedShowcase

_PROPERTIES: dict[int, StatType] = {
    1: StatType.MAX_HP,
    2: StatType.ATK,
    3: StatType.DEF,
    4: StatType.SPD,
    5: StatType.CRIT_RATE,
    6: StatType.CRIT_DMG,
    7: StatType.HEALING_BOOST,
    8: StatType.MAX_ENERGY,
    9: StatType.ENERGY_REGEN_RATE,
    10: StatType.EFFECT_HIT_RATE,
    11: StatType.EFFECT_RES,
    12: StatType.PHYSICAL_DMG_BOOST,
    13: StatType.PHYSICAL_RES_BOOST,
    14: StatType.FIRE_DMG_BOOST,
    15: StatType.FIRE_RES_BOOST,
    16: StatType.ICE_DMG_BOOST,
    17: StatType.ICE_RES_BOOST,
    18: StatType.LIGHTNING_DMG_BOOST,
    19: StatType.LIGHTNING_RES_BOOST,
    20: StatType.WIND_DMG_BOOST,
    21: StatType.WIND_RES_BOOST,
    22: StatType.QUANTUM_DMG_BOOST,
    23: StatType.QUANTUM_RES_BOOST,
    24: StatType.IMAGINARY_DMG_BOOST,
    25: StatType.IMAGINARY_RES_BOOST,
    26: StatType.BASE_HP,
    27: StatType.HP_DELTA,
    28: StatType.BASE_ATK,
    29: StatType.ATK_DELTA,
    30: StatType.BASE_DEF,
    31: StatType.DEF_DELTA,
    32: StatType.HP_BOOST,
    33: StatType.ATK_BOOST,
    34: StatType.DEF_BOOST,
    35: StatType.BASE_SPEED,
    36: StatType.INCOMING_HEALING_BOOST,
    37: StatType.PHYSICAL_RES_DELTA,
    38: StatType.FIRE_RES_DELTA,
    39: StatType.ICE_RES_DELTA,
    40: StatType.THUNDER_RES_DELTA,
    41: StatType.WIND_RES_DELTA,
    42: StatType.QUANTUM_RES_DELTA,
    43: StatType.IMAGINARY_RES_DELTA,
    51: StatType.SPEED_DELTA,
    52: StatType.CRIT_RATE_BASE,
    53: StatType.CRIT_DMG_BASE,
    54: StatType.ENERGY_REGEN_RATE_BASE,
    55: StatType.HEALING_BOOST_BASE,
    56: StatType.EFFECT_HIT_RATE_BASE,
    57: StatType.EFFECT_RES_BASE,
    58: StatType.BREAK_EFFECT,
    59: StatType.BREAK_EFFECT_BASE,
    60: StatType.MAX_ENERGY,
    71: StatType.ELATION_DMG_BOOST,
    72: StatType.ELATION_DMG_BOOST_BASE,
}
_PATHS = {
    1: Path.DESTRUCTION,
    2: Path.THE_HUNT,
    3: Path.ERUDITION,
    4: Path.HARMONY,
    5: Path.NIHILITY,
    6: Path.PRESERVATION,
    7: Path.ABUNDANCE,
    8: Path.REMEMBRANCE,
    9: Path.ELATION,
}
_ELEMENTS = {
    "physical": Element.PHYSICAL,
    "fire": Element.FIRE,
    "ice": Element.ICE,
    "lightning": Element.LIGHTNING,
    "thunder": Element.LIGHTNING,
    "wind": Element.WIND,
    "quantum": Element.QUANTUM,
    "imaginary": Element.IMAGINARY,
}


class _TextMap:
    def __init__(self, values: dict[str, Any]) -> None:
        self.values = values

    def __getitem__(self, key: object) -> str:
        if key is None or key == "":
            return ""
        value = self.values[str(key)]
        if not isinstance(value, str):
            raise KeyError(str(key))
        return value


def numeric(value: str | int | float) -> float:
    """Parse locale-formatted display numbers; percentages become ratios."""
    text = str(value).strip().replace("\u00a0", "").replace("\u202f", "").replace(" ", "")
    percent = text.endswith(("%", "\uff05"))
    text = text.rstrip("%\uff05")
    if "," in text and "." in text:
        text = (
            text.replace(".", "").replace(",", ".")
            if text.rfind(",") > text.rfind(".")
            else text.replace(",", "")
        )
    else:
        text = text.replace(",", ".")
    try:
        number = Decimal(text)
        if not number.is_finite():
            raise InvalidOperation
        return float(number / 100 if percent else number)
    except InvalidOperation:
        raise ResponseValidationError(
            "Unrecognized numeric display value.", endpoint="avatar/info"
        ) from None


def _stat(raw: dict[str, Any], descriptions: dict[str, Any], policy: AssetPolicy) -> Stat:
    identifier = int(raw["property_type"])
    kind: StatType | str = _PROPERTIES.get(identifier, f"hoyolab:{identifier}")
    descriptor = descriptions.get(str(identifier), {})
    if identifier not in _PROPERTIES and policy == AssetPolicy.STRICT:
        raise MissingAssetError("property_mapping", str(identifier), "builtin-1")
    display = str(raw.get("value", raw.get("final", "0")))
    url = descriptor.get("icon") or None
    return Stat(
        type=kind,
        value=numeric(display),
        raw_value=display,
        property_id=identifier,
        percentage=display.endswith(("%", "\uff05")),
        name=descriptor.get("name", ""),
        icon=url or "",
        icon_sources=IconSources(hoyolab=url),
        base_value=numeric(raw["base"]) if "base" in raw else None,
        added_value=numeric(raw["add"]) if "add" in raw else None,
    )


def _trace(raw: dict[str, Any]) -> Trace:
    point_type = int(raw.get("point_type", 0))
    return Trace(
        id=int(raw["point_id"]),
        level=int(raw["level"]),
        type=TraceType(point_type)
        if point_type in TraceType._value2member_map_
        else TraceType.UNKNOWN,
        icon=raw.get("item_url", ""),
        anchor=raw.get("anchor", ""),
        boosted=raw.get("is_rank_work", False),
        is_activated=raw.get("is_activated", False),
        skill_stages=raw.get("skill_stages", []),
        raw_point_type=point_type,
    )


def parse_owner_showcase(
    data: dict[str, Any],
    uid: str,
    language: Language,
    policy: AssetPolicy = AssetPolicy.STRICT,
    *,
    assets: AssetStore | None = None,
) -> OwnedShowcase:
    """Parse owner character data without depending on Enka asset availability."""
    try:
        descriptions = data.get("property_info", {})
        characters = []
        for raw in data["avatar_list"]:
            if not raw.get("properties") or not raw.get("skills"):
                raise RecordUnavailableError(
                    "Detailed character builds require matching owner cookies.",
                    endpoint="avatar/info",
                )
            stats = [_stat(item, descriptions, policy) for item in raw["properties"]]
            relics = []
            for relic in raw.get("relics", []) + raw.get("ornaments", []):
                substats = [
                    _stat(item, descriptions, policy) for item in relic.get("properties", [])
                ]
                relics.append(
                    Relic(
                        id=relic["id"],
                        level=relic["level"],
                        type=int(relic["pos"]),
                        stats=[_stat(relic["main_property"], descriptions, policy), *substats],
                        icon=relic["icon"],
                        icon_sources=IconSources(hoyolab=relic["icon"]),
                        rarity=relic["rarity"],
                        name=relic["name"],
                        reported_roll_counts=[
                            item.get("times") for item in relic.get("properties", [])
                        ],
                    )
                )
            equipment = raw.get("equip")
            cone = None
            if equipment and int(equipment.get("id", 0)):
                cone = LightCone(
                    id=equipment["id"],
                    level=equipment["level"],
                    ascension=None,
                    superimpose=equipment["rank"],
                    name=equipment["name"],
                    stats=[],
                    rarity=equipment["rarity"],
                    icon=LightConeIcon(light_cone_id=equipment["id"]),
                    icon_sources=IconSources(hoyolab=equipment["icon"]),
                    stats_available=False,
                )
            element = _ELEMENTS.get(str(raw["element"]).lower())
            path = _PATHS.get(int(raw["base_type"]))
            if element is None or path is None:
                raise MissingAssetError("element_or_path_mapping", str(raw["id"]), "builtin-1")
            character = Character(
                id=raw["id"],
                level=raw["level"],
                ascension=None,
                name=raw["name"],
                rarity=raw["rarity"],
                element=element,
                path=path,
                eidolons_unlocked=raw["rank"],
                relics=relics,
                light_cone=cone,
                traces=[_trace(item) for item in raw["skills"]],
                stats={stat.type: stat for stat in stats},
                eidolons=[
                    Eidolon(
                        id=item["id"],
                        icon=item["icon"],
                        unlocked=item["is_unlocked"],
                        icon_sources=IconSources(hoyolab=item["icon"]),
                        name=item.get("name", ""),
                        description=item.get("desc", ""),
                    )
                    for item in raw.get("ranks", [])
                ],
                affinitive_eidolons=[],
                provider="hoyolab",
                enhanced=int(raw.get("cur_enhanced_id") or 0) > 0,
                icons={
                    "avatar": IconSources(hoyolab=raw.get("icon") or None),
                    "portrait": IconSources(hoyolab=raw.get("image") or None),
                },
                missing_fields=["ascension", "light_cone.stats"] if cone else ["ascension"],
                servant_detail=raw.get("servant_detail"),
                special_skills=raw.get("special_skills", []),
                series_skill=raw.get("series_skill", []),
                extra_eidolons=raw.get("ex_ranks", []),
                enhancement_id=raw.get("cur_enhanced_id"),
                figure_path=raw.get("figure_path"),
            )
            unknown = [str(kind) for kind in character.stats if str(kind).startswith("hoyolab:")]
            if unknown:
                character.issues.append(
                    Issue(
                        code="unknown_properties",
                        message="Unmapped properties: " + ", ".join(unknown),
                    )
                )
                character.missing_fields.append("property_mapping")
            if assets is not None:
                _map_icons(character, assets, "hoyolab")
            characters.append(character)
        return OwnedShowcase(
            meta=ResponseMeta(
                provider="hoyolab",
                language=language,
                issues=[issue for character in characters for issue in character.issues],
            ),
            uid=uid,
            characters=characters,
        )
    except (ValidationError, KeyError, TypeError, ValueError):
        raise ResponseValidationError(
            "Unsupported owner character response.", endpoint="avatar/info"
        ) from None


def parse_enka_showcase(
    data: dict[str, Any],
    language: Language,
    assets: AssetStore,
    policy: AssetPolicy = AssetPolicy.STRICT,
) -> EnkaShowcase:
    """Parse raw Enka builds using only injected, preloaded metadata."""
    try:
        detail = copy.deepcopy(data["detailInfo"])
        enrichment = EnkaEnrichment(
            assets.enka_view(), _TextMap(assets.lookup("text_map", language.value))
        )
        characters = []
        issues = []
        for payload in detail.get("avatarDetailList", []):
            character = Character.model_validate(payload)
            enrichment._missing_assets = False
            try:
                enrichment._post_process_character(character)
            except KeyError:
                enrichment._missing_assets = True
            if enrichment._missing_assets:
                if policy == AssetPolicy.STRICT:
                    raise MissingAssetError(
                        "character_enrichment", str(character.id), assets.version
                    )
                issue = Issue(code="missing_assets", message="Character metadata is incomplete.")
                character.issues.append(issue)
                character.missing_fields.append("asset_enrichment")
                issues.append(issue)
            character.icons = {
                "round": IconSources(enka=character.icon.round),
                "gacha": IconSources(enka=character.icon.gacha),
            }
            _map_icons(character, assets, "enka")
            characters.append(character)
        player = Player.model_validate(detail)
        enrichment._post_process_player(player)
        if enrichment._missing_assets and not issues:
            if policy == AssetPolicy.STRICT:
                raise MissingAssetError("player_enrichment", "avatar", assets.version)
            issues.append(Issue(code="missing_assets", message="Player metadata is incomplete."))
        return EnkaShowcase(
            meta=ResponseMeta(provider="enka", language=language, issues=issues),
            uid=str(data["uid"]),
            characters=characters,
            player=player,
            ttl=data.get("ttl", 0),
            region=data.get("region"),
        )
    except (ValidationError, KeyError, TypeError, ValueError):
        raise ResponseValidationError(
            "Unsupported Enka showcase response.", provider="enka", endpoint="showcase"
        ) from None


def _map_icons(character: Character, assets: AssetStore, provider: str) -> None:
    def sources(kind: Any, identifier: str | int, url: str) -> IconSources:
        return assets.image_sources(
            kind,
            identifier,
            hoyolab=url or None if provider == "hoyolab" else None,
            enka=url or None if provider == "enka" else None,
            prefer="hoyolab" if provider == "hoyolab" else "enka",
        )

    stats = list(character.stats.values())
    if character.light_cone:
        stats.extend(character.light_cone.stats)
    for relic in character.relics:
        relic.icon_sources = sources("relic", relic.id, relic.icon)
        stats.extend(relic.stats)
    for stat in stats:
        stat.icon_sources = sources("stat", str(stat.type), stat.icon)
    for trace in character.traces:
        trace.icon_sources = sources("trace", trace.id, trace.icon)
    for eidolon in character.eidolons:
        eidolon.icon_sources = sources("eidolon", eidolon.id, eidolon.icon)
