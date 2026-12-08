"""Typed period, stage, team and mode-specific record models."""

from pydantic import Field

from ....core.models import Model, ResponseMeta
from ..enums import Mode, Schedule
from .progress import Role


class GameTime(Model):
    """Calendar components in the game server's local time, without a timezone offset.

    Attributes:
        year: Calendar year.
        month: Calendar month from the provider.
        day: Day of the month from the provider.
        hour: Hour in server-local time; defaults to zero when omitted.
        minute: Minute in server-local time; defaults to zero when omitted.
    """

    year: int
    month: int
    day: int
    hour: int = 0
    minute: int = 0


class StageAvatar(Model):
    """Compact character reference listed for an endgame stage.

    Attributes:
        id: Character or character-form identifier.
        level: Character level when reported.
        rarity: Character rarity when reported.
        icon: Character image URL when supplied.
        rank: Eidolon rank reported for this stage entry, if available.
    """

    id: int
    level: int | None = None
    rarity: int | None = None
    icon: str = ""
    rank: int | None = None


class Team(Model):
    """Character team and optional stage timing or score.

    Attributes:
        avatars: Character references included in the team.
        challenge_time: Server-local time associated with the team entry, if supplied.
        score: Provider-reported team score, when the mode supplies one.
    """

    avatars: list[StageAvatar] = Field(default_factory=list)
    challenge_time: GameTime | None = None
    score: int | None = None


class Floor(Model):
    """One endgame floor or stage and its reported clear details.

    Attributes:
        name: Localized floor or stage label.
        stars: Stars earned on this floor or stage.
        turns: Provider round count for the clear, when supplied.
        id: Upstream stage identifier.
        team_1: Team reported for the first node, if available.
        team_2: Team reported for the second node, if available.
        team_3: Team reported for the third node, if available.
        extra_stars: Additional mode-specific stars reported for this stage.
    """

    name: str
    stars: int = Field(default=0, alias="star_num")
    turns: int | None = Field(default=None, alias="round_num")
    id: int = Field(alias="maze_id")
    team_1: Team | None = Field(default=None, alias="node_1")
    team_2: Team | None = Field(default=None, alias="node_2")
    team_3: Team | None = Field(default=None, alias="node_3")
    extra_stars: int = Field(default=0, alias="extra_star_num")


class RecordPeriod(Model):
    """One period listed with a Memory of Chaos, Pure Fiction, or Shadow record.

    Attributes:
        id: Upstream schedule identifier.
        name: Localized period name, if supplied.
        status: Provider status label.
        begin_time: Period start as server-local calendar components.
        end_time: Period end as server-local calendar components.
    """

    id: int = Field(alias="schedule_id")
    name: str = Field(default="", alias="name_mi18n")
    status: str = ""
    begin_time: GameTime
    end_time: GameTime


class EndgameRecord(Model):
    """Endgame clear record for one explicitly selected schedule.

    Attributes:
        meta: Provider, language, normalization time, and known response issues.
        mode: Stable SDK identifier for the endgame mode.
        schedule: Current or previous schedule selected for this response.
        stars: Stars earned in the selected schedule.
        extra_stars: Additional mode-specific stars for the selected schedule.
        best_floor: Provider label for the best cleared floor or stage.
        best_floor_id: Identifier of that floor or stage, when supplied.
        battles: Number of battles reported for the selected schedule.
        has_data: Provider record flag; None when the source omits the flag.
        floors: Floor or stage details included in the response.
        best_floor_detail: Full details for the best floor, if returned.
        periods: Periods listed by the provider for this mode.
        schedule_id: Identifier of the selected schedule, when supplied.
    """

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
    """Anomaly Arbitration period identity and server-local bounds.

    Attributes:
        id: Upstream period group identifier.
        name: Localized period name, if supplied.
        game_version: Game version associated with the period, if supplied.
        begin_time: Period start as server-local calendar components.
        end_time: Period end as server-local calendar components.
    """

    id: int = Field(alias="group_id")
    name: str = Field(default="", alias="name_mi18n")
    game_version: str = ""
    begin_time: GameTime
    end_time: GameTime


class PeakBattle(Model):
    """Compact result for one Anomaly Arbitration boss or mob battle.

    Attributes:
        avatars: Character references used in the battle.
        score: Provider-reported score, when supplied.
        round_num: Provider-reported round count, when supplied.
    """

    avatars: list[StageAvatar] = Field(default_factory=list)
    score: int | None = None
    round_num: int | None = None


class AnomalyPeriodRecord(Model):
    """Boss and mob clear records for one Anomaly Arbitration period.

    Attributes:
        period: Period identity and time bounds.
        has_data: Whether the provider reports a challenge record for this period.
        battles: Number of battles reported for the period.
        boss_stars: Boss stars reported for the period.
        mob_stars: Mob-stage stars reported for the period.
        boss_record: Boss battle detail, if returned.
        mob_records: Mob battle details returned for the period.
    """

    period: PeakPeriod = Field(alias="group")
    has_data: bool = Field(alias="has_challenge_record")
    battles: int = Field(alias="battle_num")
    boss_stars: int
    mob_stars: int
    boss_record: PeakBattle | None = None
    mob_records: list[PeakBattle] = Field(default_factory=list)


class AnomalySummary(Model):
    """Provider summary of the best available Anomaly Arbitration result.

    Attributes:
        battles: Total battle count reported in the summary.
        mob_stars: Mob-stage stars reported in the summary.
        boss_stars: Boss stars reported in the summary.
    """

    battles: int = Field(alias="total_battle_num")
    mob_stars: int
    boss_stars: int


class AnomalyRecords(Model):
    """Anomaly Arbitration records returned for the provider-selected periods.

    Attributes:
        meta: Provider, language, normalization time, and known response issues.
        records: Returned period records; this list may not be full account history.
        best: Provider best-record summary, if supplied.
        role: Game role identity associated with these records, if supplied.
        has_more_boss_record: Provider flag indicating whether more boss-record data exists.
    """

    meta: ResponseMeta
    records: list[AnomalyPeriodRecord] = Field(alias="challenge_peak_records")
    best: AnomalySummary | None = Field(default=None, alias="challenge_peak_best_record_brief")
    role: Role | None = None
    has_more_boss_record: bool = False


class Division(Model):
    """Currency Wars division label and image.

    Additional provider division fields remain accessible in model_extra.

    Attributes:
        name: Localized division name, if supplied.
        icon: Division image URL, if supplied.
    """

    name: str = ""
    icon: str = ""


class CurrencyWarsBrief(Model):
    """Currency Wars season progression and weekly score summary.

    Attributes:
        division: Current division label and icon.
        season_level: Progression level reported for the current season.
        weekly_score: Current weekly score.
        max_weekly_score: Weekly score cap reported by the provider.
        unlocked: Whether Currency Wars is unlocked for this role.
        has_played: Whether the provider reports play in this mode.
    """

    division: Division
    season_level: int
    weekly_score: int = Field(alias="weekly_score_cur")
    max_weekly_score: int = Field(alias="weekly_score_max")
    unlocked: bool
    has_played: bool


class ArchiveBrief(Model):
    """Provider summary of one Currency Wars archive run.

    Attributes:
        archive_time: Provider-formatted run time, preserved as text.
        archive_time_ts: Run timestamp parsed from the provider field, when available.
        archive_rank: Provider rank label or numeric rank.
        remain_hp: Provider-reported remaining HP value; no unit conversion is applied.
        total_coin: Provider-reported total coin value for the run.
        lineup_coin: Provider-reported coin value associated with the lineup.
        division: Division associated with this run, if supplied.
    """

    archive_time: str | None = None
    archive_time_ts: int | None = None
    archive_rank: int | str | None = None
    remain_hp: int | None = None
    total_coin: int | None = None
    lineup_coin: int | None = None
    division: Division | None = None


class CurrencyWarsEquipment(Model):
    """Equipment entry included in a Currency Wars archive lineup.

    Attributes:
        id: Upstream equipment identifier.
        name: Localized equipment name.
        icon: Equipment image URL.
        category: Provider equipment category code, preserved as supplied.
    """

    id: int = Field(alias="equip_id")
    name: str
    icon: str
    category: str


class CurrencyWarsRole(Model):
    """Character-like role entry used in a Currency Wars archive lineup.

    The role identifier is distinct from the base character identifier.

    Attributes:
        id: Currency Wars role identifier.
        avatar_id: Base HSR character identifier.
        name: Localized role name.
        icon: Role image URL.
        stars: Provider role star value, not the character eidolon rank.
        rarity: Role rarity reported by the provider.
        is_trial: Whether the lineup entry is marked as a trial role.
        equipment: Items assigned to this role in the archived run.
    """

    id: int = Field(alias="role_id")
    avatar_id: int
    name: str
    icon: str
    stars: int = Field(alias="star")
    rarity: int
    is_trial: bool
    equipment: list[CurrencyWarsEquipment] = Field(default_factory=list, alias="equip_list")


class Lineup(Model):
    """Currency Wars archive lineup split by the provider's front and back positions.

    Attributes:
        front_roles: Role entries in front positions.
        back_roles: Role entries in back positions.
    """

    front_roles: list[CurrencyWarsRole] = Field(default_factory=list)
    back_roles: list[CurrencyWarsRole] = Field(default_factory=list)


class CurrencyWarsArchive(Model):
    """One Currency Wars archive run with its outcome summary and lineup.

    Attributes:
        type: Provider archive type code.
        brief: Run time, rank, economy, and division summary.
        lineup: Front and back roles with their assigned equipment.
    """

    type: str = Field(alias="archive_type")
    brief: ArchiveBrief
    lineup: Lineup


class CurrencyWars(Model):
    """Currency Wars account summary and archive list.

    Attributes:
        meta: Provider, language, normalization time, and known response issues.
        brief: Current division, season level, weekly score, and play status.
        archives: Run summaries and lineups included by the provider.
    """

    meta: ResponseMeta
    brief: CurrencyWarsBrief = Field(alias="grid_fight_brief")
    archives: list[CurrencyWarsArchive] = Field(
        default_factory=list, alias="grid_fight_archive_list"
    )
