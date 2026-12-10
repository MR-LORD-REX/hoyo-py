import math
from typing import Any, Literal
from ...core.models import IconSources, Issue, Model

from pydantic import AliasChoices, ConfigDict, Field, JsonValue, computed_field, field_validator, model_validator

from .constants import ASCENSION_TO_MAX_LEVEL, DMG_BONUS_PROPS, PERCENT_STAT_TYPES
from .enums import Element, Path, RelicType, StatType, TraceType
from .utils import fixed, round_down
from .icon import CharacterIcon, LightConeIcon

__all__ = ("Character", "LightCone", "Relic", "RelicSubAffix", "Stat", "Trace")


class Trace(Model):
    """Character trace, skill, or stat node enriched with localized asset data.

    Attributes:
        id: Upstream skill-tree point identifier.
        level: Current trace level, including any eidolon level boost.
        trained_level: Unboosted Enka level, retained when enrichment resolves rank bonuses.
        eidolon_bonus: Total applicable Enka rank level bonus, separate from the trained level.
        boosted: Whether an unlocked eidolon raises the displayed trace level.
        icon_sources: Matching trace icon URLs from HoYoLAB or Enka, when known.
        icon: Preferred or enriched trace icon URL.
        max_level: Maximum level from the local game metadata, if resolved.
        is_activated: Whether the node is active when the provider reports it.
        skill_stages: Raw per-level skill values from metadata; values are not normalized.
        anchor: Layout anchor used to position the trace in the skill tree.
        type: Trace category, or UNKNOWN when the provider value is unrecognized.
        name: Localized trace name, if metadata is available.
        description: Localized full trace description, if available.
        short_description: Localized short trace description, if available.
        type_description: Localized label for the trace category, if available.
        effect: Effect text supplied by trace metadata.
        tag: Trace tag supplied by metadata, if present.
    """

    model_config = ConfigDict(populate_by_name=True, extra="allow", hide_input_in_errors=True)

    id: int = Field(alias="pointId")
    level: int
    trained_level: int | None = None
    eidolon_bonus: int | None = None
    boosted: bool = False
    """Whether the level of this trace is boosted by an activated eidolon's effect."""

    # Following fields are added in post-processing
    icon_sources: IconSources = Field(default_factory=IconSources)
    icon: str = ""
    max_level: int | None = None
    is_activated: bool | None = None
    skill_stages: list[dict[str, JsonValue]] = Field(default_factory=list)
    pre_point: str | None = None
    remake: str = ""
    special_point_type: str = ""
    raw_point_type: int | None = None
    anchor: str = ""
    type: TraceType = TraceType.UNKNOWN
    name: str = ""
    description: str = ""
    short_description: str = ""
    type_description: str = ""
    effect: str = ""
    tag: str = ""


class Stat(Model):
    """Character, light-cone, relic, or trace stat with normalized numeric value.

    Attributes:
        type: Known StatType or the original provider key for an unknown property.
        percentage: Explicit percentage marker, or None when inferred from the stat type.
        raw_value: Original localized display text when supplied by HoYoLAB.
        property_id: Numeric HoYoLAB property identifier, when supplied.
        base_value: Parsed native base value when the provider exposes it.
        added_value: Parsed native added value when the provider exposes it.
        value: Numeric stat value; percentage stats are stored as ratios such as 0.1 for 10 percent.
        name: Localized stat label, if metadata is available.
        icon_sources: Matching stat icon URLs from HoYoLAB or Enka, when known.
        icon: Preferred or enriched stat icon URL.
        is_percentage: Whether the value represents a percentage, from the explicit marker or type.
        formatted_value: Display-ready text using the model's percentage and precision rules.
    """

    model_config = ConfigDict(populate_by_name=True, extra="allow", hide_input_in_errors=True)

    type: StatType | str

    @field_validator("type", mode="before")
    @classmethod
    def _normalize_stat_type(cls, value: StatType | str) -> StatType | str:
        try:
            return StatType(value)
        except ValueError:
            return value

    percentage: bool | None = None
    raw_value: str | None = None
    native_name: str | None = None
    property_id: int | None = None
    base_value: float | None = None
    added_value: float | None = None
    value: float
    roll_count: int | None = Field(None, ge=0)

    # Following fields are added in post-processing
    name: str = ""
    icon_sources: IconSources = Field(default_factory=IconSources)
    icon: str = ""

    @computed_field
    @property
    def is_percentage(self) -> bool:
        """Whether the stat is a percentage stat."""
        return (
            self.percentage if self.percentage is not None else str(self.type) in PERCENT_STAT_TYPES
        )

    @computed_field
    @property
    def formatted_value(self) -> str:
        """The formatted value of the stat."""
        if self.raw_value is not None:
            if self.type in {StatType.SPD, StatType.SPEED_DELTA}:
                return fixed(self.value, 2)
            return self.raw_value
        if self.is_percentage:
            # Match Enka's floor(value * 1000) / 10 without an intermediate
            # multiplication by 100 that can introduce another binary error.
            return f"{math.floor(self.value * 1000) / 10:.1f}%"
        if self.type in {StatType.SPD, StatType.SPEED_DELTA}:
            return fixed(self.value, 2)
        return str(int(round_down(self.value, 0)))

    @property
    def upgrade_count(self) -> int | None:
        """Upgrades after the initial contribution, when the source reports a count."""
        return max(self.roll_count - 1, 0) if self.roll_count is not None else None


class NativeProperty(Model):
    """Native HoYoLAB servant property with values preserved as displayed text.

    Attributes:
        property_type: Numeric upstream property identifier.
        base: Provider-formatted base value, if supplied.
        add: Provider-formatted added value, if supplied.
        final: Provider-formatted final value, if supplied.
    """

    model_config = ConfigDict(extra="allow", hide_input_in_errors=True)
    property_type: int
    base: str | None = None
    add: str | None = None
    final: str | None = None


class NativeSkill(Model):
    """Native HoYoLAB special skill or servant skill entry.

    Attributes:
        point_id: Upstream skill or trace identifier, if supplied.
        point_type: Raw upstream point type code; it is not mapped to TraceType here.
        level: Skill level, if returned.
        item_url: Skill icon URL, if supplied.
        is_activated: Activation state, if supplied.
    """

    model_config = ConfigDict(extra="allow", hide_input_in_errors=True)
    point_id: str | None = None
    point_type: int | None = None
    level: int | None = None
    item_url: str | None = None
    is_activated: bool | None = None


class ServantDetail(Model):
    """Native HoYoLAB memosprite or servant details.

    Attributes:
        id: Upstream servant identifier.
        name: Localized servant name.
        icon: Servant image URL.
        properties: Native displayed properties, retaining their source text.
        skills: Native servant skills included in the response.
        is_health_secret: Health-visibility flag as returned by HoYoLAB.
    """

    model_config = ConfigDict(populate_by_name=True, extra="allow", hide_input_in_errors=True)
    id: int = Field(alias="servant_id")
    name: str = Field(alias="servant_name")
    icon: str = Field(alias="servant_icon")
    properties: list[NativeProperty] = Field(default_factory=list, alias="servant_properties")
    skills: list[NativeSkill] = Field(default_factory=list, alias="servant_skills")
    is_health_secret: bool = False


class LightCone(Model):
    """Equipped light cone and its provider or metadata-derived stats.

    Attributes:
        id: Upstream light-cone identifier.
        level: Current light-cone level.
        ascension: Promotion phase from zero through six, or None if unresolved.
        ascension_inferred: Whether the phase was inferred rather than reported by Enka.
        superimpose: Superimposition rank from one through five.
        name: Localized light-cone name after enrichment.
        stats: Light-cone stat entries; native detailed responses may contain calculated base stats.
        icon: LightConeIcon URL builder for this light cone identifier.
        rarity: Light-cone rarity when known.
        path: Light-cone Path; Path.NONE or a raw string can signal unresolved metadata.
        icon_sources: Matching image URLs from HoYoLAB or Enka, when known.
        stats_available: Whether the parser resolved the light-cone stat block.
        max_level: Maximum level implied by the known ascension phase, or None if unresolved.
    """

    model_config = ConfigDict(
        arbitrary_types_allowed=True,
        populate_by_name=True,
        extra="allow",
        hide_input_in_errors=True,
    )

    id: int = Field(alias="tid")
    level: int
    ascension: Literal[0, 1, 2, 3, 4, 5, 6] | None = Field(0, alias="promotion")
    ascension_inferred: bool = Field(
        False, description="Whether ascension is inferred from levels or base stats."
    )
    superimpose: Literal[1, 2, 3, 4, 5] = Field(alias="rank")
    name: str  # Returned as text map hash in the API response
    native_name: str | None = None
    stats: list[Stat] = Field(alias="props")

    # Following fields are added in post-processing
    icon: LightConeIcon = LightConeIcon(light_cone_id=0)
    rarity: Literal[2, 3, 4, 5] = 3
    path: Path | str = Path.NONE
    icon_sources: IconSources = Field(default_factory=IconSources)
    stats_available: bool = True

    @computed_field
    @property
    def max_level(self) -> Literal[20, 30, 40, 50, 60, 70, 80] | None:
        """Light Cone's max level."""
        return None if self.ascension is None else ASCENSION_TO_MAX_LEVEL[self.ascension]

    @field_validator("name", mode="before")
    @classmethod
    def _stringify_name(cls, value: int) -> str:
        return str(value)

    @model_validator(mode="before")
    @classmethod
    def _flatten_flat(cls, values: dict[str, Any]) -> dict[str, Any]:
        values = dict(values)
        flat_ = values.pop("_flat", {})
        values.update(flat_)
        return values


class RelicSubAffix(Model):
    """Raw roll metadata for one relic sub-affix.

    Attributes:
        id: Upstream affix identifier.
        cnt: Number of rolls reported for this affix.
        step: Upstream affix step value, if supplied.
    """

    model_config = ConfigDict(populate_by_name=True, extra="allow", hide_input_in_errors=True)

    id: int = Field(alias="affixId")
    cnt: int
    step: int | None = None

    @field_validator("id", "cnt", "step", mode="before")
    @classmethod
    def _reject_boolean_affix_inputs(cls, value: Any) -> Any:
        if isinstance(value, bool):
            raise ValueError("Relic affix identifiers, counts and steps must be integers")
        return value


class Relic(Model):
    """Equipped HSR relic with provider properties and optional asset enrichment.

    Attributes:
        id: Upstream relic item identifier.
        level: Current relic level.
        type: Relic slot, represented by RelicType.
        main_affix_id: Main affix identifier when supplied.
        stats: Stat entries, with the main stat first when present.
        sub_affix_list: Raw sub-affix roll metadata from Enka, when available.
        icon_sources: Matching relic icon URLs from HoYoLAB or Enka, when known.
        icon: Preferred or enriched relic icon URL.
        rarity: Relic rarity when known.
        set_id: Relic set identifier when resolved; None when unavailable.
        set_name: Localized set name when resolved; None when unavailable.
        name: Provider-supplied localized relic item name, when available.
        stats_derived: Whether missing numeric affixes were reconstructed from metadata.
        reported_roll_counts: HoYoLAB sub-stat roll counts in provider order; these do not infer roll sizes.
        main_stat: First stat entry, or None when no stat entries exist.
        sub_stats: Stat entries after the first item.
    """

    model_config = ConfigDict(populate_by_name=True, extra="allow", hide_input_in_errors=True)

    id: int = Field(alias="tid")
    level: int = 0
    type: RelicType
    main_affix_id: int | None = Field(None, alias="mainAffixId")

    stats: list[Stat] = Field(default_factory=list, alias="props")
    sub_affix_list: list[RelicSubAffix] = Field(alias="subAffixList", default_factory=list)

    # The following fields are added in post-processing
    icon_sources: IconSources = Field(default_factory=IconSources)
    icon: str = ""
    rarity: Literal[2, 3, 4, 5] = 3
    set_id: int | None = None
    set_name: str | None = None
    name: str = ""
    stats_derived: bool = False
    reported_roll_counts: list[int | None] = Field(default_factory=list)

    @field_validator("level", "main_affix_id", mode="before")
    @classmethod
    def _reject_boolean_relic_inputs(cls, value: Any) -> Any:
        if isinstance(value, bool):
            raise ValueError("Relic levels and affix identifiers must be integers")
        return value

    @field_validator("set_name", mode="before")
    @classmethod
    def _stringify_set_name(cls, value: Any) -> str | None:
        return None if value is None else str(value)

    @model_validator(mode="before")
    @classmethod
    def _extract_props(cls, v: dict[str, Any]) -> dict[str, Any]:
        v = dict(v)
        if "_flat" in v:
            v.setdefault("props", v.pop("_flat", {}).get("props", []))
        return v

    @computed_field
    @property
    def main_stat(self) -> Stat | None:
        """The relic's main stat."""
        return self.stats[0] if self.stats else None

    @computed_field
    @property
    def sub_stats(self) -> list[Stat]:
        """The relic's sub-stats."""
        return self.stats[1:]


class Eidolon(Model):
    """One standard or additional eidolon entry for a character.

    Attributes:
        id: Upstream eidolon identifier.
        icon: Eidolon image URL.
        unlocked: Whether this eidolon is marked as unlocked.
        icon_sources: Matching image URLs from HoYoLAB or Enka, when known.
        name: Localized eidolon name, if metadata provides one.
        description: Localized eidolon description, if metadata provides one.
    """

    model_config = ConfigDict(populate_by_name=True, extra="allow", hide_input_in_errors=True)

    id: int
    icon: str
    unlocked: bool
    icon_sources: IconSources = Field(default_factory=IconSources)
    name: str = ""
    description: str = ""


class EquippedRelicSet(Model):
    """One equipped set at its active two- or four-piece threshold."""

    set_id: int
    name: str | None
    relic_count: Literal[2, 4]

    @model_validator(mode="before")
    @classmethod
    def _discard_legacy_icon(cls, value: Any) -> Any:
        if isinstance(value, dict):
            return {key: item for key, item in value.items() if key != "icon"}
        return value


class PreferredStats(Model):
    """Native preferred-substat selection and its reported contribution totals."""

    recommended: list[StatType | str]
    custom: list[StatType | str]
    is_custom_valid: bool
    selected: list[StatType | str]
    source: Literal["custom", "recommended"]
    counts: dict[StatType | str, int | None]
    total: int | None


class Character(Model):
    """Detailed HSR character build normalized from HoYoLAB or Enka.

    In best-effort parsing, inspect missing_fields and issues before relying on fields
    that require metadata enrichment.

    Attributes:
        level: Current character level.
        ascension: Promotion phase from zero through six, or None if unresolved.
        ascension_inferred: Whether the phase was inferred from level or native base stats.
        id: Exact character or character-form identifier.
        traces: Character trace and skill-tree entries.
        light_cone: Equipped light cone, or None when the character has no cone.
        relics: Equipped relics and their reported stats.
        equipped_relic_sets: Active two/four-piece cavern relic set summaries.
        equipped_planar_sets: Active matching sphere/rope planar set summaries.
        eidolons: Standard eidolon entries with unlock state.
        eidolons_unlocked: Number of standard eidolon ranks unlocked.
        affinitive_eidolons: Additional eidolon entries supplied by the provider.
        is_assist: Whether the provider marks this entry as an assist character.
        icon: CharacterIcon URL builder for the exact character form.
        name: Localized character name after enrichment.
        rarity: Character rarity when known.
        element: Character Element when known.
        path: Character Path when known.
        stats: Final stat mapping keyed by StatType or an unknown provider key.
        enhanced: Whether the provider reports an active enhanced form for this entry.
        enhancement_id: Current enhanced-form identifier, when reported by the provider.
        servant_detail: Memosprite or servant details, when returned by HoYoLAB.
        special_skills: Native special skill entries, when returned.
        series_skill: Native series skill entries, when returned.
        extra_eidolons: Native additional eidolon entries, when returned.
        max_level: Level cap implied by ascension, or None if ascension is unknown.
        highest_dmg_bonus_stat: Highest returned elemental damage bonus; ties favor the character element.
        provider: Source used to normalize this build: hoyolab or enka.
        icons: Image variants indexed by parser-defined labels.
        missing_fields: Names of data fields or enrichments that could not be resolved.
        issues: Safe explanations for partial data or enrichment gaps.
    """

    model_config = ConfigDict(
        arbitrary_types_allowed=True,
        populate_by_name=True,
        extra="allow",
        hide_input_in_errors=True,
    )

    level: int
    ascension: Literal[0, 1, 2, 3, 4, 5, 6] | None = Field(0, alias="promotion")
    ascension_inferred: bool = Field(
        False, description="Whether ascension is inferred from levels or base stats."
    )
    id: int = Field(alias="avatarId")
    traces: list[Trace] = Field(alias="skillTreeList")
    light_cone: LightCone | None = Field(None, alias="equipment")
    relics: list[Relic] = Field(alias="relicList", default_factory=list)
    equipped_relic_sets: list[EquippedRelicSet] = Field(default_factory=list)
    equipped_planar_sets: list[EquippedRelicSet] = Field(default_factory=list)
    preferred_stats: PreferredStats | None = None
    eidolons: list[Eidolon] = Field(default_factory=list)
    eidolons_unlocked: int = Field(0, alias="rank")
    affinitive_eidolons: list[Eidolon] = Field(alias="exRankList", default_factory=list)
    is_assist: bool | None = Field(None, alias="_assist")

    # Following fields are added in post-processing
    icon: CharacterIcon = CharacterIcon(character_id=0)
    name: str = ""
    native_name: str | None = None
    rarity: Literal[4, 5] = 4
    element: Element = Element.FIRE
    path: Path = Path.ABUNDANCE
    stats: dict[StatType | str, Stat] = Field(default_factory=dict)
    figure_path: str | None = None

    enhanced: bool = Field(False, alias="enhanceId")
    enhancement_id: int | None = Field(
        None, validation_alias=AliasChoices("enhancedId", "enhancement_id")
    )
    servant_detail: ServantDetail | None = None
    special_skills: list[NativeSkill] = Field(default_factory=list)
    series_skill: list[NativeSkill] = Field(default_factory=list)
    extra_eidolons: list[NativeSkill] = Field(default_factory=list)

    @model_validator(mode="before")
    @classmethod
    def _normalize_enhanced_id(cls, value: dict[str, Any]) -> dict[str, Any]:
        if isinstance(value, dict):
            identifier = value.get("enhancedId", value.get("enhancement_id"))
            if identifier is None:
                return value
            value = dict(value)
            value.pop("enhanced", None)
            value["enhanceId"] = int(identifier) > 0
        return value

    @computed_field
    @property
    def max_level(self) -> Literal[20, 30, 40, 50, 60, 70, 80] | None:
        """Character's max level."""
        return None if self.ascension is None else ASCENSION_TO_MAX_LEVEL[self.ascension]

    @computed_field
    @property
    def highest_dmg_bonus_stat(self) -> Stat:
        """Character's highest damage bonus stat, the one of their element wins ties."""
        element_stat_type = DMG_BONUS_PROPS.get(self.element, StatType.PHYSICAL_DMG_BOOST)
        return max(
            (stat for stat in self.stats.values() if stat.type in DMG_BONUS_PROPS.values()),
            key=lambda stat: (stat.value, stat.type == element_stat_type),
            default=Stat(type=StatType(element_stat_type), value=0),
        )

    @property
    def display_stats(self) -> list[Stat]:
        """Available final stats in a stable order, without inventing absent data."""
        ordered = [
            StatType.MAX_HP, StatType.ATK, StatType.DEF, StatType.SPD,
            StatType.CRIT_RATE, StatType.CRIT_DMG, StatType.BREAK_EFFECT,
            StatType.HEALING_BOOST, StatType.ENERGY_REGEN_RATE,
            StatType.EFFECT_HIT_RATE, StatType.EFFECT_RES, StatType.ELATION_DMG_BOOST,
            *DMG_BONUS_PROPS.values(),
        ]
        result = [self.stats[kind] for kind in ordered if kind in self.stats]
        result.extend(stat for kind, stat in self.stats.items() if kind not in ordered)
        return result

    @property
    def own_dmg_bonus_stat(self) -> Stat | None:
        """The returned bonus for this character's element, if the source supplied it."""
        key = DMG_BONUS_PROPS.get(self.element)
        return self.stats.get(key) if key is not None else None

    @field_validator("affinitive_eidolons", mode="before")
    @classmethod
    def _convert_affinitive_eidolons(cls, value: list[int]) -> list[dict[str, Any]]:
        if not value or not isinstance(value[0], int):
            return value
        # The API only gives the IDs of unlocked ones and there is no asset data for them,
        # so the icon is derived from the ID ({character_id}{index:02}) like Enka's site does.
        entries = []
        for id_ in value:
            icon = f"https://enka.network/ui/hsr/SpriteOutput/SkillIcons/Avatar/{id_ // 100}/SkillIcon_{id_ // 100}_ExRank{id_ % 100:02}.png"
            entries.append(
                {
                    "id": id_,
                    "icon": icon,
                    "unlocked": True,
                    "icon_sources": IconSources(enka=icon, prefer="enka"),
                }
            )
        return entries

    @field_validator("light_cone", mode="before")
    @classmethod
    def __no_light_cone(cls, value: dict[str, Any] | None) -> dict[str, Any] | None:
        return value or None

    provider: str = "enka"
    icons: dict[str, IconSources] = Field(default_factory=dict)
    missing_fields: list[str] = Field(default_factory=list)
    issues: list[Issue] = Field(default_factory=list)
