"""Owner-only real-time notes."""

from datetime import datetime, timedelta

from pydantic import Field

from ....core.models import Model, ResponseMeta


class Expedition(Model):
    """One active or completed assignment in the owner's notes.

    Attributes:
        name: Localized name of the expedition or assignment.
        status: Provider status label for this assignment.
        remaining: Time until the assignment completes, as a timedelta.
        avatars: Character names or identifiers assigned to the expedition.
    """

    name: str = ""
    status: str = ""
    remaining: timedelta = Field(default=timedelta(0), alias="remaining_time")
    avatars: list[str] = Field(default_factory=list)


class Notes(Model):
    """Owner-only real-time stamina, assignments, training, and activity counters.

    Durations use timedelta; observed_at is the provider timestamp for this snapshot.

    Attributes:
        meta: Provider, language, normalization time, and known response issues.
        stamina: Current spendable Trailblaze Power.
        max_stamina: Current stamina cap reported by the provider.
        stamina_recovery: Time until stamina is expected to reach its current cap.
        stamina_full_at: Provider timestamp when stamina is expected to reach its cap.
        reserved_stamina: Current reserve Trailblaze Power.
        reserve_full: Whether the reserve stamina store is full.
        active_expeditions: Number of accepted expeditions currently running.
        max_expeditions: Maximum simultaneous expeditions reported by the provider.
        expeditions: Per-expedition status, remaining time, and assigned characters.
        training_score: Current daily training score.
        max_training_score: Daily training score cap.
        universe_score: Current Simulated Universe weekly score.
        max_universe_score: Simulated Universe weekly score cap.
        echo_of_war_remaining: Echo of War weekly count reported as available.
        echo_of_war_limit: Echo of War weekly count limit.
        divergent_universe_unlocked: Whether the Divergent Universe weekly activity is unlocked.
        divergent_universe_score: Current Divergent Universe weekly score.
        max_divergent_universe_score: Divergent Universe weekly score cap.
        divergent_universe_exp_full: Whether the Divergent Universe weekly experience is full.
        currency_wars_score: Current Currency Wars weekly score.
        max_currency_wars_score: Currency Wars weekly score cap.
        period_score: Current weekly score for Currency Wars or Divergent Universe, depending on
            the activity represented by the provider payload.
        period_max_score: Highest score unlocked for the corresponding weekly activity.
        observed_at: UTC time when HoYoLAB observed this notes snapshot.
    """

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
