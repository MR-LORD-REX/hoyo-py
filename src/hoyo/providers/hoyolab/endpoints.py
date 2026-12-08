"""Provider hosts and typed routing metadata shared by game-specific registries."""

from dataclasses import dataclass
from typing import Literal

RECORD_BASE_URL = "https://sg-act-public-api.hoyolab.com/event/game_record/"


@dataclass(frozen=True)
class HoYoLABEndpoint:
    """A route's purpose, authentication category, TTL and SDK support status."""

    path: str
    purpose: str
    access: Literal["public", "owner", "general"]
    base_url: str
    ttl: float = 30
    include_role: bool = True
    implemented: bool = True

    @property
    def url(self) -> str:
        return self.base_url + self.path


RECORD_CARD = HoYoLABEndpoint(
    path="getGameRecordCard",
    purpose="Account game roles; the SDK uses the explicit cookie account internally",
    access="public",
    base_url=RECORD_BASE_URL + "card/wapi/",
    include_role=False,
)
