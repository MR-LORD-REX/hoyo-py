"""Native HoYoLAB data and raw Enka builds normalized into the same owned models."""

from __future__ import annotations

import copy
import math
from decimal import Decimal, InvalidOperation
from typing import Any

from pydantic import ValidationError

from ...._vendor.enka_hsr.enrichment import EnkaEnrichment
from ....core.errors import (
    CharacterNotFoundError,
    ConfigurationError,
    MissingAssetError,
    RecordUnavailableError,
    ResponseValidationError,
)
from ....core.locale import Language
from ....core.models import AssetPolicy, IconSources, Issue, PlayerInfo, ResponseMeta
from ..assets.store import AssetStore
from ..enums import Element, Path, StatType
from ..models.character import (
    Character,
    CharacterIcon,
    CharacterSummary,
    Eidolon,
    LightCone,
    LightConeIcon,
    LightConeSummary,
    Player,
    Relic,
    Stat,
    Trace,
)
from ..models.characters import EnkaCharacters, OwnedCharacters
from ..models.profile import EnkaProfile
from .images import build_character_images
from .localization import localized_item_name, localized_label
from .promotions import ASCENSION_BREAKPOINTS, ascension_for_level, match_ascensions
from .relic_sets import build_equipped_relic_sets, resolve_native_relic_sets
from .rolls import apply_native_preferences, attach_enka_roll_counts, canonical_substat_type
from .traces import parse_native_trace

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


def _light_cone_stats(
    cone: LightCone,
    descriptions: dict[str, Any],
    assets: AssetStore,
    language: Language = Language.ENGLISH,
) -> list[Stat]:
    if cone.ascension is None:
        return []
    identifier = f"{cone.id}:{cone.ascension}"
    try:
        promotion = assets.lookup("promotions", "equipment")[str(cone.id)][str(cone.ascension)]
        stats = []
        for property_id, kind, base_key, growth_key in (
            (26, StatType.BASE_HP, "BaseHP", "HPAdd"),
            (28, StatType.BASE_ATK, "BaseAttack", "AttackAdd"),
            (30, StatType.BASE_DEF, "BaseDefence", "DefenceAdd"),
        ):
            base, growth = promotion[base_key], promotion[growth_key]
            if not all(
                isinstance(value, (int, float))
                and not isinstance(value, bool)
                and math.isfinite(value)
                and value >= 0
                for value in (base, growth)
            ):
                raise ValueError("Invalid light-cone growth metadata")
            value = base + growth * (cone.level - 1)
            if not math.isfinite(value):
                raise ValueError("Invalid calculated light-cone stat")
            descriptor = descriptions.get(str(property_id), {})
            url = descriptor.get("icon") or None
            native_name = descriptor.get("name", "")
            name = localized_label(assets, language, str(kind), native_name)
            stats.append(
                Stat(
                    type=kind,
                    value=value,
                    percentage=False,
                    property_id=property_id,
                    name=name,
                    native_name=native_name if name != native_name else None,
                    icon=url or "",
                    icon_sources=IconSources(hoyolab=url),
                )
            )
        return stats
    except (MissingAssetError, KeyError, TypeError, ValueError, OverflowError):
        raise MissingAssetError("promotions.equipment", identifier, assets.version) from None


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


def _stat(
    raw: dict[str, Any],
    descriptions: dict[str, Any],
    policy: AssetPolicy,
    *,
    substat: bool = False,
    assets: AssetStore | None = None,
    language: Language = Language.ENGLISH,
) -> Stat:
    identifier = int(raw["property_type"])
    kind: StatType | str = _PROPERTIES.get(identifier, f"hoyolab:{identifier}")
    if substat:
        kind = canonical_substat_type(kind)
    descriptor = descriptions.get(str(identifier), {})
    if identifier not in _PROPERTIES and policy == AssetPolicy.STRICT:
        raise MissingAssetError("property_mapping", str(identifier), "builtin-1")
    display = str(raw.get("value", raw.get("final", "0")))
    url = descriptor.get("icon") or None
    native_name = descriptor.get("name", "")
    name = localized_label(assets, language, str(kind), native_name)
    return Stat(
        type=kind,
        value=numeric(display),
        raw_value=display,
        property_id=identifier,
        percentage=display.endswith(("%", "\uff05")),
        name=name,
        native_name=native_name if name != native_name else None,
        roll_count=raw.get("times") if substat else None,
        icon=url or "",
        icon_sources=IconSources(hoyolab=url),
        base_value=numeric(raw["base"]) if "base" in raw else None,
        added_value=numeric(raw["add"]) if "add" in raw else None,
    )


def _trace(raw: dict[str, Any], assets: AssetStore | None = None) -> Trace:
    return parse_native_trace(raw, assets)


def _native_servant(raw: Any) -> Any:
    if raw is None or raw == {}:
        return None
    if (
        isinstance(raw, dict)
        and set(raw)
        == {
            "servant_id",
            "servant_name",
            "servant_icon",
            "servant_properties",
            "servant_skills",
            "is_health_secret",
        }
        and (
            type(raw["servant_id"]) in {int, str}
            and raw["servant_id"] in (0, "0")
            and raw["servant_name"] == ""
            and raw["servant_icon"] == ""
            and raw["servant_properties"] == []
            and raw["servant_skills"] == []
            and raw["is_health_secret"] is False
        )
    ):
        return None
    return raw


def _native_affinitive(item: dict[str, Any]) -> Eidolon:
    payload = dict(item)
    identifier = int(payload["id"])
    icon = payload["icon"]
    payload["unlocked"] = payload.pop("is_unlocked")
    payload["description"] = payload.pop("desc", "")
    inferred = (
        "https://enka.network/ui/hsr/SpriteOutput/SkillIcons/Avatar/"
        f"{identifier // 100}/SkillIcon_{identifier // 100}_ExRank{identifier % 100:02}.png"
    )
    payload["icon_sources"] = IconSources(hoyolab=icon or None, enka=inferred, prefer="hoyolab")
    return Eidolon.model_validate(payload)


def parse_owner_characters(
    data: dict[str, Any],
    uid: str,
    language: Language,
    policy: AssetPolicy = AssetPolicy.STRICT,
    *,
    assets: AssetStore | None = None,
    player: PlayerInfo | None = None,
    character_id: int | None = None,
) -> OwnedCharacters:
    """Parse owner character data without depending on Enka asset availability."""
    try:
        descriptions = data.get("property_info", {})
        characters = []
        for raw in select_characters(data["avatar_list"], "id", character_id, "hoyolab"):
            if not raw.get("properties") or not raw.get("skills"):
                raise RecordUnavailableError(
                    "Detailed character builds require matching owner cookies.",
                    endpoint="avatar/info",
                )
            stats = [
                _stat(item, descriptions, policy, assets=assets, language=language)
                for item in raw["properties"]
            ]
            relics = []
            for relic in raw.get("relics", []) + raw.get("ornaments", []):
                substats = [
                    _stat(
                        item, descriptions, policy, substat=True, assets=assets, language=language
                    )
                    for item in relic.get("properties", [])
                ]
                relics.append(
                    Relic(
                        id=relic["id"],
                        level=relic["level"],
                        type=int(relic["pos"]),
                        stats=[
                            _stat(
                                relic["main_property"],
                                descriptions,
                                policy,
                                assets=assets,
                                language=language,
                            ),
                            *substats,
                        ],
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
            character_phase = ascension_for_level(raw["level"])
            character_resolved = raw["level"] not in ASCENSION_BREAKPOINTS
            character_issues = []
            if equipment and int(equipment.get("id", 0)):
                cone_name = localized_item_name(
                    assets,
                    language,
                    "light_cone",
                    equipment["id"],
                    "EquipmentName",
                    equipment["name"],
                )
                cone_path = Path.NONE
                if assets is not None:
                    try:
                        cone_path = Path(
                            assets.lookup("light_cone", equipment["id"])["AvatarBaseType"]
                        )
                    except (MissingAssetError, KeyError, ValueError):
                        pass
                cone = LightCone(
                    id=equipment["id"],
                    level=equipment["level"],
                    ascension=ascension_for_level(equipment["level"]),
                    ascension_inferred=True,
                    superimpose=equipment["rank"],
                    name=cone_name,
                    native_name=equipment["name"] if cone_name != equipment["name"] else None,
                    path=cone_path,
                    stats=[],
                    rarity=equipment["rarity"],
                    icon=LightConeIcon(light_cone_id=equipment["id"]),
                    icon_sources=IconSources(hoyolab=equipment["icon"]),
                    stats_available=False,
                )
            cone_resolved = cone is None or cone.level not in ASCENSION_BREAKPOINTS
            if assets is not None and not (character_resolved and cone_resolved):
                try:
                    matched = match_ascensions(raw["id"], raw["level"], cone, stats, assets)
                    if matched is not None:
                        character_phase, cone_phase = matched
                        character_resolved = cone_resolved = True
                        if cone is not None:
                            cone.ascension = cone_phase
                except MissingAssetError as error:
                    if policy == AssetPolicy.STRICT:
                        raise
                    character_issues.append(
                        Issue(code="missing_assets", message=str(error), endpoint="avatar/info")
                    )
            if cone is not None and cone_resolved and assets is not None:
                try:
                    cone.stats = _light_cone_stats(cone, descriptions, assets, language)
                    cone.stats_available = bool(cone.stats)
                except MissingAssetError as error:
                    if policy == AssetPolicy.STRICT:
                        raise
                    issue = Issue(code="missing_assets", message=str(error), endpoint="avatar/info")
                    if issue not in character_issues:
                        character_issues.append(issue)
            element = _ELEMENTS.get(str(raw["element"]).lower())
            path = _PATHS.get(int(raw["base_type"]))
            if element is None or path is None:
                raise MissingAssetError("element_or_path_mapping", str(raw["id"]), "builtin-1")
            character_name = localized_item_name(
                assets, language, "characters", raw["id"], "AvatarName", raw["name"]
            )
            character = Character(
                id=raw["id"],
                level=raw["level"],
                ascension=character_phase,
                ascension_inferred=True,
                icon=CharacterIcon(character_id=raw["id"]),
                name=character_name,
                native_name=raw["name"] if character_name != raw["name"] else None,
                rarity=raw["rarity"],
                element=element,
                path=path,
                eidolons_unlocked=raw["rank"],
                relics=relics,
                light_cone=cone,
                traces=[_trace(item, assets) for item in raw["skills"]],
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
                affinitive_eidolons=[_native_affinitive(item) for item in raw.get("ex_ranks", [])],
                is_assist=None,
                provider="hoyolab",
                issues=character_issues,
                enhanced=int(raw.get("cur_enhanced_id") or 0) > 0,
                icons=build_character_images(
                    raw["id"],
                    "hoyolab",
                    hoyolab_avatar=raw.get("icon"),
                    hoyolab_portrait=raw.get("image"),
                    hoyolab_card=raw.get("figure_path"),
                ),
                missing_fields=[] if character_resolved else ["ascension"],
                servant_detail=_native_servant(raw.get("servant_detail")),
                special_skills=raw.get("special_skills", []),
                series_skill=raw.get("series_skill", []),
                extra_eidolons=raw.get("ex_ranks", []),
                enhancement_id=raw.get("cur_enhanced_id"),
                figure_path=raw.get("figure_path"),
            )
            if cone is not None:
                if not cone.stats_available:
                    character.missing_fields.append("light_cone.stats")
                if not cone_resolved:
                    character.missing_fields.append("light_cone.ascension")
            if cone is not None and cone.path == Path.NONE:
                character.missing_fields.append("light_cone.path")
            unknown = [str(kind) for kind in character.stats if str(kind).startswith("hoyolab:")]
            if unknown:
                character.issues.append(
                    Issue(
                        code="unknown_properties",
                        message="Unmapped properties: " + ", ".join(unknown),
                    )
                )
                character.missing_fields.append("property_mapping")
            metadata_policy = policy if assets is not None else AssetPolicy.BEST_EFFORT
            resolve_native_relic_sets(character, assets, language, metadata_policy)
            build_equipped_relic_sets(character, assets, language, metadata_policy)
            apply_native_preferences(
                character,
                data.get("recommend_property", {}).get(str(character.id)),
                _PROPERTIES,
                policy,
            )
            if assets is not None:
                _map_icons(character, assets, "hoyolab")
            characters.append(character)
        return OwnedCharacters(
            meta=ResponseMeta(
                provider="hoyolab",
                language=language,
                issues=[issue for character in characters for issue in character.issues],
            ),
            uid=uid,
            player=player if player is not None else PlayerInfo(uid=uid),
            characters=characters,
        )
    except (ValidationError, KeyError, TypeError, ValueError):
        raise ResponseValidationError(
            "Unsupported owner character response.", endpoint="avatar/info"
        ) from None


def parse_enka_characters(
    data: dict[str, Any],
    language: Language,
    assets: AssetStore,
    policy: AssetPolicy = AssetPolicy.STRICT,
    *,
    character_id: int | None = None,
) -> EnkaCharacters:
    """Parse raw Enka builds using only injected, preloaded metadata."""
    try:
        detail = copy.deepcopy(data["detailInfo"])
        enrichment = EnkaEnrichment(
            assets.enka_view(), _TextMap(assets.lookup("text_map", language.value))
        )
        characters = []
        for payload in select_characters(
            detail.get("avatarDetailList", []), "avatarId", character_id, "enka"
        ):
            payload.setdefault("_assist", False)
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
            character.icons = build_character_images(character.id, "enka")
            character.figure_path = character.icon.card
            build_equipped_relic_sets(character, assets, language, policy)
            attach_enka_roll_counts(character, assets)
            _map_icons(character, assets, "enka")
            characters.append(character)
        player, player_issues = parse_enka_player(data, assets, policy)
        return EnkaCharacters(
            meta=ResponseMeta(
                provider="enka",
                language=language,
                issues=[issue for character in characters for issue in character.issues]
                + player_issues,
            ),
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


def validate_character_id(value: int | str) -> int:
    """Normalize an exact game character/form ID without accepting booleans or floats."""
    normalized = str(value).strip()
    if (
        isinstance(value, bool)
        or not normalized.isascii()
        or not normalized.isdigit()
        or int(normalized) < 1
    ):
        raise ConfigurationError("A character ID must be a positive integer.")
    return int(normalized)


def select_characters(
    entries: list[dict[str, Any]], key: str, character_id: int | None, provider: str
) -> list[dict[str, Any]]:
    """Filter raw entries before parsing builds or resolving their metadata."""
    if not isinstance(entries, list) or any(not isinstance(entry, dict) for entry in entries):
        raise ResponseValidationError("Unsupported character list.", provider=provider)
    if character_id is None:
        return entries
    matching = [entry for entry in entries if str(entry.get(key)) == str(character_id)]
    if not matching:
        raise CharacterNotFoundError(character_id, provider=provider)
    return matching


def parse_enka_player(
    data: dict[str, Any], assets: AssetStore, policy: AssetPolicy = AssetPolicy.STRICT
) -> tuple[Player, list[Issue]]:
    """Parse player information without inspecting or calculating any character build."""
    try:
        player = Player.model_validate(data["detailInfo"])
        if str(player.uid) != str(data["uid"]):
            raise ValueError("Player UID mismatch")
        issues = []
        try:
            icon = assets.lookup("avatars", player.icon)["Icon"]
            player.icon = "https://enka.network/ui/hsr/" + icon.lstrip("/")
        except (MissingAssetError, KeyError):
            if policy == AssetPolicy.STRICT:
                raise MissingAssetError("avatars", player.icon, assets.version) from None
            player.icon = ""
            issues.append(Issue(code="missing_assets", message="Player icon metadata is missing."))
        return player, issues
    except (ValidationError, KeyError, TypeError, ValueError):
        raise ResponseValidationError(
            "Unsupported Enka player response.", provider="enka", endpoint="showcase"
        ) from None


def parse_owner_summaries(
    data: dict[str, Any], assets: AssetStore, policy: AssetPolicy = AssetPolicy.STRICT
) -> tuple[list[CharacterSummary], list[Issue]]:
    """Project the index's entire owned roster without requiring detailed build fields."""
    try:
        characters = []
        issues = []
        for raw in select_characters(data["avatar_list"], "id", None, "hoyolab"):
            element = _ELEMENTS.get(str(raw["element"]).lower())
            path = _PATHS.get(int(raw["base_type"]))
            if element is None or path is None:
                raise MissingAssetError("element_or_path_mapping", str(raw["id"]), "builtin-1")
            cone = None
            equipment = raw.get("equip")
            if equipment and int(equipment.get("id", 0)):
                cone_path = None
                try:
                    cone_path = Path(assets.lookup("light_cone", equipment["id"])["AvatarBaseType"])
                except (MissingAssetError, KeyError, ValueError):
                    if policy == AssetPolicy.STRICT:
                        raise MissingAssetError(
                            "light_cone", str(equipment["id"]), assets.version
                        ) from None
                    issues.append(
                        Issue(code="missing_assets", message="Light-cone path is missing.")
                    )
                cone = LightConeSummary(
                    name=equipment["name"],
                    rarity=equipment["rarity"],
                    path=cone_path,
                    icon=equipment.get("icon") or None,
                    level=equipment["level"],
                )
            characters.append(
                CharacterSummary(
                    id=raw["id"],
                    name=raw["name"],
                    level=raw["level"],
                    rarity=raw["rarity"],
                    path=path,
                    element=element,
                    icon=raw.get("icon") or None,
                    light_cone=cone,
                )
            )
        return characters, issues
    except (ValidationError, KeyError, TypeError, ValueError):
        raise ResponseValidationError(
            "Unsupported compact owner roster.", endpoint="index"
        ) from None


def parse_enka_profile(
    data: dict[str, Any],
    language: Language,
    assets: AssetStore,
    policy: AssetPolicy = AssetPolicy.STRICT,
) -> EnkaProfile:
    """Read public roster metadata without parsing relics, traces or final statistics."""
    try:
        player, issues = parse_enka_player(data, assets, policy)
        names = _TextMap(assets.lookup("text_map", language.value))
        characters = []
        for raw in select_characters(
            data["detailInfo"].get("avatarDetailList", []), "avatarId", None, "enka"
        ):
            identifier = raw["avatarId"]
            name = rarity = path = element = None
            try:
                entry = assets.lookup("characters", identifier)
                name = names[entry["AvatarName"]["Hash"]]
                rarity = entry["Rarity"]
                path = Path(entry["AvatarBaseType"])
                element = Element(entry["Element"])
            except (MissingAssetError, KeyError, ValueError):
                if policy == AssetPolicy.STRICT:
                    raise MissingAssetError("characters", str(identifier), assets.version) from None
                issues.append(
                    Issue(
                        code="missing_assets", message="Character summary metadata is incomplete."
                    )
                )
            cone = None
            equipment = raw.get("equipment")
            if equipment and int(equipment.get("tid", 0)):
                cone_name = cone_rarity = cone_path = None
                try:
                    entry = assets.lookup("light_cone", equipment["tid"])
                    cone_name = names[entry["EquipmentName"]["Hash"]]
                    cone_rarity = entry["Rarity"]
                    cone_path = Path(entry["AvatarBaseType"])
                except (MissingAssetError, KeyError, ValueError):
                    if policy == AssetPolicy.STRICT:
                        raise MissingAssetError(
                            "light_cone", str(equipment["tid"]), assets.version
                        ) from None
                    issues.append(
                        Issue(
                            code="missing_assets",
                            message="Light-cone summary metadata is incomplete.",
                        )
                    )
                cone = LightConeSummary(
                    name=cone_name,
                    rarity=cone_rarity,
                    path=cone_path,
                    icon=LightConeIcon(light_cone_id=equipment["tid"]).image,
                    level=equipment["level"],
                )
            characters.append(
                CharacterSummary(
                    id=identifier,
                    icon=CharacterIcon(character_id=identifier).round,
                    rarity=rarity,
                    path=path,
                    element=element,
                    level=raw["level"],
                    name=name,
                    light_cone=cone,
                )
            )
        return EnkaProfile(
            meta=ResponseMeta(provider="enka", language=language, issues=issues),
            uid=str(data["uid"]),
            player=player,
            characters=characters,
            ttl=data.get("ttl", 0),
            region=data.get("region"),
        )
    except (ValidationError, KeyError, TypeError, ValueError):
        raise ResponseValidationError(
            "Unsupported Enka profile response.", provider="enka", endpoint="showcase"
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
