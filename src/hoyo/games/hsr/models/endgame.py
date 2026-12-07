"""Typed period, stage, team and mode-specific record models."""

from pydantic import Field

from ....core.models import Model, ResponseMeta
from ..enums import Mode, Schedule
from .progress import Role


class GameTime(Model):
    """Server-local calendar components; these are not implicitly UTC."""

    year: int
    month: int
    day: int
    hour: int = 0
    minute: int = 0


class StageAvatar(Model):
    """A character reference used in a stage, not a complete character build."""

    id: int
    level: int | None = None
    rarity: int | None = None
    icon: str = ""
    rank: int | None = None


class Team(Model):
    """Stage team, preserving additional mode-specific fields."""

    avatars: list[StageAvatar] = Field(default_factory=list)
    challenge_time: GameTime | None = None
    score: int | None = None


class Floor(Model):
    """A cleared stage with optional teams, turns and score."""

    name: str
    stars: int = Field(default=0, alias="star_num")
    turns: int | None = Field(default=None, alias="round_num")
    id: int = Field(alias="maze_id")
    team_1: Team | None = Field(default=None, alias="node_1")
    team_2: Team | None = Field(default=None, alias="node_2")
    team_3: Team | None = Field(default=None, alias="node_3")
    extra_stars: int = Field(default=0, alias="extra_star_num")


class RecordPeriod(Model):
    """A record period returned by a mode; retains extra boss metadata."""

    id: int = Field(alias="schedule_id")
    name: str = Field(default="", alias="name_mi18n")
    status: str = ""
    begin_time: GameTime
    end_time: GameTime


class EndgameRecord(Model):
    """MoC/PF/Shadow record for the explicitly selected period."""

    meta: ResponseMeta
    mode: Mode
    schedule: Schedule
    stars: int = Field(alias="star_num")
    extra_stars: int = Field(default=0, alias="extra_star_num")
    best_floor: str = Field(default="", alias="max_floor")
    best_floor_id: int | None = Field(default=None, alias="max_floor_id")
    battles: int = Field(default=0, alias="battle_num")
    has_data: bool | None = None
    floors: list[Floor] = Field(default_factory=list, alias="all_floor_detail")
    best_floor_detail: Floor | None = Field(default=None, alias="max_floor_detail")
    periods: list[RecordPeriod] = Field(default_factory=list, alias="groups")
    schedule_id: int | None = None


class PeakPeriod(Model):
    """Anomaly period identifiers and server-local bounds."""

    id: int = Field(alias="group_id")
    name: str = Field(default="", alias="name_mi18n")
    game_version: str = ""
    begin_time: GameTime
    end_time: GameTime


class PeakBattle(Model):
    """Anomaly battle details, retaining new mode-specific fields."""

    avatars: list[StageAvatar] = Field(default_factory=list)
    score: int | None = None
    round_num: int | None = None


class AnomalyPeriodRecord(Model):
    """Boss/mob clear state in one Anomaly period."""

    period: PeakPeriod = Field(alias="group")
    has_data: bool = Field(alias="has_challenge_record")
    battles: int = Field(alias="battle_num")
    boss_stars: int
    mob_stars: int
    boss_record: PeakBattle | None = None
    mob_records: list[PeakBattle] = Field(default_factory=list)


class AnomalySummary(Model):
    """Provider-reported best available Anomaly stars and battle count."""

    battles: int = Field(alias="total_battle_num")
    mob_stars: int
    boss_stars: int


class AnomalyRecords(Model):
    """Anomaly period records and optional provider best-record summary."""

    meta: ResponseMeta
    records: list[AnomalyPeriodRecord] = Field(alias="challenge_peak_records")
    best: AnomalySummary | None = Field(default=None, alias="challenge_peak_best_record_brief")
    role: Role | None = None
    has_more_boss_record: bool = False


class Division(Model):
    """CW rank information; new division fields remain accessible in model_extra."""

    name: str = ""
    icon: str = ""


class CurrencyWarsBrief(Model):
    """CW rank, ascension level, weekly points, and collection progress."""

    division: Division
    season_level: int
    weekly_score: int = Field(alias="weekly_score_cur")
    max_weekly_score: int = Field(alias="weekly_score_max")
    unlocked: bool
    has_played: bool


class ArchiveBrief(Model):
    """One CW run's reported outcome and economy."""

    archive_time: str | None = None
    archive_time_ts: int | None = None
    archive_rank: int | str | None = None
    remain_hp: int | None = None
    total_coin: int | None = None
    lineup_coin: int | None = None
    division: Division | None = None


class CurrencyWarsEquipment(Model):
    """An equipped item in a CW run."""

    id: int = Field(alias="equip_id")
    name: str
    icon: str
    category: str


class CurrencyWarsRole(Model):
    """A CW role, whose role ID differs from its base character ID."""

    id: int = Field(alias="role_id")
    avatar_id: int
    name: str
    icon: str
    stars: int = Field(alias="star")
    rarity: int
    is_trial: bool
    equipment: list[CurrencyWarsEquipment] = Field(default_factory=list, alias="equip_list")


class Lineup(Model):
    """CW lineup with typed character references and preserved mode additions."""

    front_roles: list[CurrencyWarsRole] = Field(default_factory=list)
    back_roles: list[CurrencyWarsRole] = Field(default_factory=list)


class CurrencyWarsArchive(Model):
    """A CW run, its outcome, and selected lineup."""

    type: str = Field(alias="archive_type")
    brief: ArchiveBrief
    lineup: Lineup


class CurrencyWars(Model):
    """Currency Wars account summary and recent run archive."""

    meta: ResponseMeta
    brief: CurrencyWarsBrief = Field(alias="grid_fight_brief")
    archives: list[CurrencyWarsArchive] = Field(
        default_factory=list, alias="grid_fight_archive_list"
    )
