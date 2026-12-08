"""Separate banner, event, and endgame schedule models."""

from datetime import datetime

from pydantic import AliasChoices, Field, computed_field

from ....core.models import Model, ResponseMeta


class TimeWindow(Model):
    """Start and end instants for a scheduled activity.

    Attributes:
        starts_at: Time the activity begins, normalized to a timezone-aware UTC datetime.
        ends_at: Time the activity ends, normalized to a timezone-aware UTC datetime.
    """

    starts_at: datetime = Field(alias="start_ts")
    ends_at: datetime = Field(alias="end_ts")


class Item(Model):
    """Localized item shown as a reward or calendar entry.

    Attributes:
        id: Upstream item identifier.
        name: Localized item name; an empty string means none was supplied.
        icon: Item image URL, if supplied.
        rarity: Item rarity when the provider reports it.
        quantity: Reward quantity when the provider reports it.
    """

    id: int = Field(alias="item_id")
    name: str = Field(default="", validation_alias="name")
    icon: str = ""
    rarity: int | None = None
    quantity: int | None = Field(default=None, alias="num")


class FeaturedItem(Model):
    """Character or light cone featured in a warp pool.

    Attributes:
        id: Upstream character or light-cone identifier.
        name: Localized featured item name.
        icon: Image URL from one of the provider icon fields.
        rarity: Featured item rarity.
    """

    id: int = Field(alias="item_id")
    name: str = Field(alias="item_name")
    icon: str = Field(validation_alias=AliasChoices("icon_url", "item_url", "icon"))
    rarity: int


class Banner(Model):
    """Character or light-cone warp banner and its schedule.

    Attributes:
        id: Upstream banner identifier.
        name: Localized banner name, if supplied.
        type: Provider banner type code.
        version: Game version associated with the banner, if supplied.
        characters: Featured characters in this banner.
        light_cones: Featured light cones in this banner.
        time: Provider start and end times for the banner.
    """

    id: int
    name: str = ""
    type: str
    version: str = ""
    characters: list[FeaturedItem] = Field(default_factory=list, alias="avatar_list")
    light_cones: list[FeaturedItem] = Field(default_factory=list, alias="equip_list")
    time: TimeWindow = Field(alias="time_info")


class Event(Model):
    """Calendar activity with progress, reward, and schedule data.

    Attributes:
        id: Upstream activity identifier.
        name: Localized activity name.
        version: Game version associated with the activity, if supplied.
        type: Provider activity type code.
        status: Provider status label; may be empty when not supplied.
        current_progress: Current progress value reported by the provider.
        total_progress: Total progress value reported by the provider.
        rewards: Items listed as rewards for the activity.
        time: Provider start and end times for the activity.
    """

    id: int
    name: str
    version: str = ""
    type: str = Field(alias="act_type")
    status: str = Field(default="", alias="act_status")
    current_progress: int = 0
    total_progress: int = 0
    rewards: list[Item] = Field(default_factory=list, alias="reward_list")
    time: TimeWindow = Field(alias="time_info")


class EndgameSchedule(Model):
    """Endgame activity window, separate from calendar events and clear records.

    Attributes:
        id: Upstream schedule group identifier.
        name: Localized endgame activity name.
        mode: Provider challenge type code.
        status: Provider status label, if supplied.
        current_progress: Current progress value reported by the provider.
        total_progress: Total progress value reported by the provider.
        time: Provider start and end times for the schedule.
        rewards: Items listed as rewards for the schedule.
    """

    id: int = Field(alias="group_id")
    name: str = Field(alias="name_mi18n")
    mode: str = Field(alias="challenge_type")
    status: str = ""
    current_progress: int = 0
    total_progress: int = 0
    time: TimeWindow = Field(alias="time_info")
    rewards: list[Item] = Field(default_factory=list, alias="reward_list")


class Calendar(Model):
    """Full authenticated HoYoLAB calendar response.

    Attributes:
        meta: Provider, language, normalization time, and known response issues.
        character_banners: Character warp banners in this calendar response.
        light_cone_banners: Light-cone warp banners in this calendar response.
        events: Calendar event activities.
        endgames: Endgame schedule windows, separate from record results.
        server_time: HoYoLAB clock used to classify current and upcoming windows.
        game_version: Current game version reported by HoYoLAB.
    """

    meta: ResponseMeta
    character_banners: list[Banner] = Field(default_factory=list, alias="avatar_card_pool_list")
    light_cone_banners: list[Banner] = Field(default_factory=list, alias="equip_card_pool_list")
    events: list[Event] = Field(default_factory=list, alias="act_list")
    endgames: list[EndgameSchedule] = Field(default_factory=list, alias="challenge_list")
    server_time: datetime = Field(alias="now")
    game_version: str = Field(alias="cur_game_version")


class Events(Model):
    """Event-only projection of the account calendar response.

    Attributes:
        meta: Provider, language, normalization time, and known response issues.
        events: Calendar event activities returned by HoYoLAB.
        server_time: HoYoLAB clock accompanying the event list.
    """

    meta: ResponseMeta
    events: list[Event]
    server_time: datetime


class Banners(Model):
    """Warp banner projection of the account calendar response.

    Attributes:
        meta: Provider, language, normalization time, and known response issues.
        characters: Character warp banners.
        light_cones: Light-cone warp banners.
        server_time: HoYoLAB clock accompanying the banner lists.
    """

    meta: ResponseMeta
    characters: list[Banner]
    light_cones: list[Banner]
    server_time: datetime


class EndgameSchedules(Model):
    """Endgame schedule projection, explicitly excluding event activities and clear records.

    Attributes:
        meta: Provider, language, normalization time, and known response issues.
        schedules: Endgame mode windows returned by HoYoLAB.
        server_time: HoYoLAB clock used by the computed availability lists.
        available: Returned schedules whose windows contain server_time.
        upcoming: Returned schedules whose start time is after server_time.
    """

    meta: ResponseMeta
    schedules: list[EndgameSchedule]
    server_time: datetime

    @computed_field
    @property
    def available(self) -> list[EndgameSchedule]:
        """Currently running modes according to the provider's own server clock."""
        return [
            item
            for item in self.schedules
            if item.time.starts_at <= self.server_time < item.time.ends_at
        ]

    @computed_field
    @property
    def upcoming(self) -> list[EndgameSchedule]:
        """Future mode schedules returned by HoYoLAB; no speculative predictions."""
        return [item for item in self.schedules if item.time.starts_at > self.server_time]
