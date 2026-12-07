"""Owner-only real-time notes."""

from datetime import datetime, timedelta

from pydantic import Field

from ....core.models import Model, ResponseMeta


class Expedition(Model):
    """An assignment and its remaining duration in seconds."""

    name: str = ""
    status: str = ""
    remaining: timedelta = Field(default=timedelta(0), alias="remaining_time")
    avatars: list[str] = Field(default_factory=list)


class Notes(Model):
    """Private real-time stamina, assignments, training, and weekly counters."""

    meta: ResponseMeta
    stamina: int = Field(alias="current_stamina")
    max_stamina: int
    stamina_recovery: timedelta = Field(alias="stamina_recover_time")
    stamina_full_at: datetime | None = Field(default=None, alias="stamina_full_ts")
    reserved_stamina: int = Field(alias="current_reserve_stamina")
    reserve_full: bool = Field(alias="is_reserve_stamina_full")
    active_expeditions: int = Field(alias="accepted_epedition_num")
    max_expeditions: int = Field(alias="total_expedition_num")
    expeditions: list[Expedition] = Field(default_factory=list)
    training_score: int = Field(alias="current_train_score")
    max_training_score: int = Field(alias="max_train_score")
    universe_score: int = Field(alias="current_rogue_score")
    max_universe_score: int = Field(alias="max_rogue_score")
    echo_of_war_remaining: int = Field(alias="weekly_cocoon_cnt")
    echo_of_war_limit: int = Field(alias="weekly_cocoon_limit")
    divergent_universe_unlocked: bool = Field(default=False, alias="rogue_tourn_weekly_unlocked")
    divergent_universe_score: int = Field(default=0, alias="rogue_tourn_weekly_cur")
    max_divergent_universe_score: int = Field(default=0, alias="rogue_tourn_weekly_max")
    divergent_universe_exp_full: bool = Field(default=False, alias="rogue_tourn_exp_is_full")
    currency_wars_score: int = Field(default=0, alias="grid_fight_weekly_cur")
    max_currency_wars_score: int = Field(default=0, alias="grid_fight_weekly_max")
    period_score: int = 0
    period_max_score: int = 0
    observed_at: datetime = Field(alias="current_ts")
