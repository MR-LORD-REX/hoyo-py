"""Owner progress and public overview models."""

from pydantic import Field

from ....core.models import Model, ResponseMeta


class AchievementCategory(Model):
    """Completion counts for one achievement series.

    Attributes:
        id: Upstream series identifier.
        name: Localized series name.
        current: Achievements completed in this series.
        total: Maximum achievement count reported for this series.
    """

    id: int = Field(alias="series_id")
    name: str
    current: int = Field(alias="cur")
    total: int = Field(alias="max")


class AchievementProgress(Model):
    """Owner achievement medal counts and per-series progress.

    Attributes:
        meta: Provider, language, normalization time, and known response issues.
        gold: Number of gold medals reported by HoYoLAB.
        silver: Number of silver medals reported by HoYoLAB.
        bronze: Number of bronze medals reported by HoYoLAB.
        categories: Achievement series and their current and total counts.
    """

    meta: ResponseMeta
    gold: int = Field(alias="gold_num")
    silver: int = Field(alias="silver_num")
    bronze: int = Field(alias="copper_num")
    categories: list[AchievementCategory] = Field(alias="list")


class MapProgress(Model):
    """Treasure chest counts for one map entrance.

    Attributes:
        id: Upstream map entrance identifier.
        name: Localized map entrance name.
        current: Chests found in this map entrance.
        total: Maximum chest count reported for this map entrance.
    """

    id: int
    name: str
    current: int = Field(alias="cur_chest")
    total: int = Field(alias="max_chest")


class WorldProgress(Model):
    """Treasure chest counts grouped by world.

    The model reports source counts and does not calculate a completion rate.

    Attributes:
        id: Upstream world identifier.
        name: Localized world name.
        current: Chests found across the world.
        total: Maximum chest count reported for the world.
        maps: Per-entrance chest counts within the world.
    """

    id: int = Field(alias="world_id")
    name: str
    current: int = Field(alias="world_cur")
    total: int = Field(alias="world_max")
    maps: list[MapProgress] = Field(default_factory=list, alias="map_entrances")


class ExplorationProgress(Model):
    """Owner world and map treasure progress, not a complete quest catalog.

    Attributes:
        meta: Provider, language, normalization time, and known response issues.
        worlds: Worlds with their reported aggregate and map entrance counts.
    """

    meta: ResponseMeta
    worlds: list[WorldProgress] = Field(alias="world_list")


class Overview(Model):
    """Public account counts and labels from the game-record index.

    Attributes:
        active_days: Number of active days reported by HoYoLAB.
        characters: Number of owned characters reported by HoYoLAB.
        achievements: Number of achievements reported as completed.
        chests: Number of chests found, as reported by the index.
        abyss_label: Provider-formatted endgame progress label; may be empty.
        pets: Pet count when the index includes it, otherwise None.
    """

    active_days: int
    characters: int = Field(alias="avatar_num")
    achievements: int = Field(alias="achievement_num")
    chests: int = Field(alias="chest_num")
    abyss_label: str = Field(default="", alias="abyss_process")
    pets: int | None = Field(default=None, alias="pet_num")


class Role(Model):
    """HSR game role identity, distinct from the HoYoLAB account identity.

    Attributes:
        uid: HSR game UID for this role.
        server: Provider server identifier associated with the role.
        nickname: In-game player name, if returned.
        level: Trailblaze level, if returned.
    """

    uid: str = Field(alias="role_id")
    server: str
    nickname: str | None = None
    level: int | None = None
