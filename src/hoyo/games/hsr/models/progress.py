"""Owner progress and public overview models."""

from pydantic import Field

from ....core.models import Model, ResponseMeta


class AchievementCategory(Model):
    """Progress for an achievement series."""

    id: int = Field(alias="series_id")
    name: str
    current: int = Field(alias="cur")
    total: int = Field(alias="max")


class AchievementProgress(Model):
    """Private medal counts and achievement category progress."""

    meta: ResponseMeta
    gold: int = Field(alias="gold_num")
    silver: int = Field(alias="silver_num")
    bronze: int = Field(alias="copper_num")
    categories: list[AchievementCategory] = Field(alias="list")


class MapProgress(Model):
    """Treasure counts for a map entrance."""

    id: int
    name: str
    current: int = Field(alias="cur_chest")
    total: int = Field(alias="max_chest")


class WorldProgress(Model):
    """Treasure progress grouped by world, without an invented completion rate."""

    id: int = Field(alias="world_id")
    name: str
    current: int = Field(alias="world_cur")
    total: int = Field(alias="world_max")
    maps: list[MapProgress] = Field(default_factory=list, alias="map_entrances")


class ExplorationProgress(Model):
    """Private world/map treasure progress; not a full quest/collectible catalog."""

    meta: ResponseMeta
    worlds: list[WorldProgress] = Field(alias="world_list")


class Overview(Model):
    """Public counts and overview labels supplied by the game-record index."""

    active_days: int
    characters: int = Field(alias="avatar_num")
    achievements: int = Field(alias="achievement_num")
    chests: int = Field(alias="chest_num")
    abyss_label: str = Field(default="", alias="abyss_process")
    pets: int | None = Field(default=None, alias="pet_num")


class Role(Model):
    """Game identity, distinct from the HoYoLAB account identity."""

    uid: str = Field(alias="role_id")
    server: str
    nickname: str | None = None
    level: int | None = None
