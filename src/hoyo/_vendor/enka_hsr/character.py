from typing import Any, Literal
from ...core.models import IconSources, Issue, Model

from pydantic import ConfigDict, Field, JsonValue, computed_field, field_validator, model_validator

from .constants import ASCENSION_TO_MAX_LEVEL, DMG_BONUS_PROPS, PERCENT_STAT_TYPES
from .enums import Element, Path, RelicType, StatType, TraceType
from .utils import round_down
from .icon import CharacterIcon, LightConeIcon

__all__ = ("Character", "LightCone", "Relic", "RelicSubAffix", "Stat", "Trace")


class Trace(Model):
    """Represents a character's trace (skill).

    Attributes:
        id: The trace's ID.
        level: The trace's level.
        boosted: Whether the trace's level is boosted by an activated eidolon's effect.
        icon: The trace's icon.
        max_level: The trace's maximum level.
        anchor: The trace's anchor.
        type: The trace's type.
    """

    model_config = ConfigDict(populate_by_name=True, extra="allow", hide_input_in_errors=True)

    id: int = Field(alias="pointId")
    level: int
    boosted: bool = False
    """Whether the level of this trace is boosted by an activated eidolon's effect."""

    # Following fields are added in post-processing
    icon_sources: IconSources = Field(default_factory=IconSources)
    icon: str = ""
    max_level: int | None = None
    is_activated: bool | None = None
    skill_stages: list[dict[str, JsonValue]] = Field(default_factory=list)
    anchor: str = ""
    type: TraceType = TraceType.UNKNOWN
    name: str = ""
    description: str = ""
    short_description: str = ""
    type_description: str = ""
    effect: str = ""
    tag: str = ""


class Stat(Model):
    """Represents a HSR stat.

    Attributes:
        type: The type of the stat.
        value: The value of the stat.
        name: The name of the stat.
        icon: The icon of the stat.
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
    property_id: int | None = None
    base_value: float | None = None
    added_value: float | None = None
    value: float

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
        if self.is_percentage:
            return f"{round_down(self.value * 100, 1)}%"
        if self.type in {StatType.SPD, StatType.SPEED_DELTA}:
            return str(round_down(self.value, 2))
        return str(int(round_down(self.value, 0)))


class NativeProperty(Model):
    """A native servant property preserving displayed precision and ID."""

    model_config = ConfigDict(extra="allow", hide_input_in_errors=True)
    property_type: int
    base: str | None = None
    add: str | None = None
    final: str | None = None


class NativeSkill(Model):
    """A native special/servant skill; unreported fields remain None."""

    model_config = ConfigDict(extra="allow", hide_input_in_errors=True)
    point_id: str | None = None
    point_type: int | None = None
    level: int | None = None
    item_url: str | None = None
    is_activated: bool | None = None


class ServantDetail(Model):
    """Typed HoYoLAB memosprite information, without inventing hidden values."""

    model_config = ConfigDict(populate_by_name=True, extra="allow", hide_input_in_errors=True)
    id: int = Field(alias="servant_id")
    name: str = Field(alias="servant_name")
    icon: str = Field(alias="servant_icon")
    properties: list[NativeProperty] = Field(default_factory=list, alias="servant_properties")
    skills: list[NativeSkill] = Field(default_factory=list, alias="servant_skills")
    is_health_secret: bool = False


class LightCone(Model):
    """Represents a light cone (weapon.)

    Attributes:
        id: The light cone's ID.
        level: The light cone's level.
        ascension: The light cone's ascension level.
        superimpose: The light cone's superimpose level.
        name: The name of the light cone.
        stats: The stats of the light cone.
        rarity: The rarity of the light cone.
        icon: The icon of the light cone.
        path: The light cone's path.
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
        False, description="Whether ascension comes from level inference rather than the provider."
    )
    superimpose: Literal[1, 2, 3, 4, 5] = Field(alias="rank")
    name: str  # Returned as text map hash in the API response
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
    """Represents a relic's sub-stat information.

    Attributes:
        id: The ID of the sub-stat.
        cnt: The count of the sub-stat.
        step: The step of the sub-stat.
    """

    model_config = ConfigDict(populate_by_name=True, extra="allow", hide_input_in_errors=True)

    id: int = Field(alias="affixId")
    cnt: int
    step: int | None = None


class Relic(Model):
    """Represents a relic in HSR.

    Attributes:
        id: The relic's ID.
        level: The relic's level.
        type: The relic's type.
        main_affix_id: The ID of the main affix.
        set_name: The name of the relic set.
        set_id: The ID of the relic set.
        stats: The stats of the relic.
        sub_affix_list: List of sub-stat information for the relic.
        icon: The icon of the relic.
        rarity: The rarity of the relic.
    """

    model_config = ConfigDict(populate_by_name=True, extra="allow", hide_input_in_errors=True)

    id: int = Field(alias="tid")
    level: int = 0
    type: RelicType
    main_affix_id: int | None = Field(None, alias="mainAffixId")

    stats: list[Stat] = Field(alias="props")
    sub_affix_list: list[RelicSubAffix] = Field(alias="subAffixList", default_factory=list)

    # The following fields are added in post-processing
    icon_sources: IconSources = Field(default_factory=IconSources)
    icon: str = ""
    rarity: Literal[2, 3, 4, 5] = 3
    set_id: int = 0
    set_name: str = ""
    name: str = ""
    reported_roll_counts: list[int | None] = Field(default_factory=list)

    @field_validator("set_name", mode="before")
    @classmethod
    def _stringify_set_name(cls, value: int) -> str:
        return str(value)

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
    """Represents a character's eidolon.

    Attributes:
        id: The eidolon's ID.
        icon: The eidolon's icon.
        unlocked: Whether the eidolon is unlocked.
    """

    model_config = ConfigDict(populate_by_name=True, extra="allow", hide_input_in_errors=True)

    id: int
    icon: str
    unlocked: bool
    icon_sources: IconSources = Field(default_factory=IconSources)
    name: str = ""
    description: str = ""


class Character(Model):
    """Represents a character in HSR.

    Attributes:
        level: The character's level.
        ascension: The character's ascension level.
        id: The character's ID.
        traces: List of the character's traces (skills).
        light_cone: The character's light cone (weapon).
        relics: List of the character's relics.
        eidolons: List of the character's eidolons.
        eidolons_unlocked: The number of unlocked eidolons.
        affinitive_eidolons: List of the character's unlocked affinitive eidolons,
            added in game version 4.7
        is_assist: Whether the character is an assist character.
        icon: The character's icon.
        name: The character's name.
        rarity: The character's rarity.
        element: The character's element (type.)
        path: The character's path.
        stats: The character's stats.
        enhanced: Whether the character's traces are enhanced.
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
        False, description="Whether ascension comes from level inference rather than the provider."
    )
    id: int = Field(alias="avatarId")
    traces: list[Trace] = Field(alias="skillTreeList")
    light_cone: LightCone | None = Field(None, alias="equipment")
    relics: list[Relic] = Field(alias="relicList", default_factory=list)
    eidolons: list[Eidolon] = Field(default_factory=list)
    eidolons_unlocked: int = Field(0, alias="rank")
    affinitive_eidolons: list[Eidolon] = Field(alias="exRankList", default_factory=list)
    is_assist: bool = Field(False, alias="_assist")

    # Following fields are added in post-processing
    icon: CharacterIcon = CharacterIcon(character_id=0)
    name: str = ""
    rarity: Literal[4, 5] = 4
    element: Element = Element.FIRE
    path: Path = Path.ABUNDANCE
    stats: dict[StatType | str, Stat] = Field(default_factory=dict)

    enhanced: bool = Field(False, alias="enhanceId")
    enhancement_id: int | None = None
    servant_detail: ServantDetail | None = None
    special_skills: list[NativeSkill] = Field(default_factory=list)
    series_skill: list[NativeSkill] = Field(default_factory=list)
    extra_eidolons: list[NativeSkill] = Field(default_factory=list)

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

    @field_validator("affinitive_eidolons", mode="before")
    @classmethod
    def _convert_affinitive_eidolons(cls, value: list[int]) -> list[dict[str, Any]]:
        if not value or not isinstance(value[0], int):
            return value
        # The API only gives the IDs of unlocked ones and there is no asset data for them,
        # so the icon is derived from the ID ({character_id}{index:02}) like Enka's site does.
        return [
            {
                "id": id_,
                "icon": f"https://enka.network/ui/hsr/SpriteOutput/SkillIcons/Avatar/{id_ // 100}/SkillIcon_{id_ // 100}_ExRank{id_ % 100:02}.png",
                "unlocked": True,
            }
            for id_ in value
        ]

    @field_validator("light_cone", mode="before")
    @classmethod
    def __no_light_cone(cls, value: dict[str, Any] | None) -> dict[str, Any] | None:
        return value or None

    provider: str = "enka"
    icons: dict[str, IconSources] = Field(default_factory=dict)
    missing_fields: list[str] = Field(default_factory=list)
    issues: list[Issue] = Field(default_factory=list)
