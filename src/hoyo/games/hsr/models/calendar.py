"""Separate banner, event, and endgame schedule models."""

from datetime import datetime

from pydantic import AliasChoices, Field, computed_field

from ....core.models import Model, ResponseMeta


class TimeWindow(Model):
    """Timezone-aware UTC instants from upstream epoch seconds."""

    starts_at: datetime = Field(alias="start_ts")
    ends_at: datetime = Field(alias="end_ts")


class Item(Model):
    """A localized featured/reward item."""

    id: int = Field(alias="item_id")
    name: str = Field(default="", validation_alias="name")
    icon: str = ""
    rarity: int | None = None
    quantity: int | None = Field(default=None, alias="num")


class FeaturedItem(Model):
    """A featured character or light cone from a warp pool."""

    id: int = Field(alias="item_id")
    name: str = Field(alias="item_name")
    icon: str = Field(validation_alias=AliasChoices("icon_url", "item_url", "icon"))
    rarity: int


class Banner(Model):
    """A character/light-cone warp and its available or upcoming window."""

    id: int
    name: str = ""
    type: str
    version: str = ""
    characters: list[FeaturedItem] = Field(default_factory=list, alias="avatar_list")
    light_cones: list[FeaturedItem] = Field(default_factory=list, alias="equip_list")
    time: TimeWindow = Field(alias="time_info")


class Event(Model):
    """An activity; never included in EndgameSchedules."""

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
    """An endgame calendar entry, separate from event activities and clear records."""

    id: int = Field(alias="group_id")
    name: str = Field(alias="name_mi18n")
    mode: str = Field(alias="challenge_type")
    status: str = ""
    current_progress: int = 0
    total_progress: int = 0
    time: TimeWindow = Field(alias="time_info")
    rewards: list[Item] = Field(default_factory=list, alias="reward_list")


class Calendar(Model):
    """One authenticated calendar response; convenience methods project its lists."""

    meta: ResponseMeta
    character_banners: list[Banner] = Field(default_factory=list, alias="avatar_card_pool_list")
    light_cone_banners: list[Banner] = Field(default_factory=list, alias="equip_card_pool_list")
    events: list[Event] = Field(default_factory=list, alias="act_list")
    endgames: list[EndgameSchedule] = Field(default_factory=list, alias="challenge_list")
    server_time: datetime = Field(alias="now")
    game_version: str = Field(alias="cur_game_version")


class Events(Model):
    """Available/upcoming activities from the account calendar."""

    meta: ResponseMeta
    events: list[Event]
    server_time: datetime


class Banners(Model):
    """Character and light-cone warp schedules."""

    meta: ResponseMeta
    characters: list[Banner]
    light_cones: list[Banner]
    server_time: datetime


class EndgameSchedules(Model):
    """Endgame mode windows, explicitly excluding event activities."""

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
