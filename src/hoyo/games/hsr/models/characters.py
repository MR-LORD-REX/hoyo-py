"""Owner roster and public featured-build response envelopes."""

from typing import Literal

from ....core.models import Model, PlayerInfo, ResponseMeta
from .character import Character, Player


class OwnedResponse(Model):
    """Owner identity selected by game UID and region from the record card."""

    meta: ResponseMeta
    uid: str
    player: PlayerInfo


class OwnedCharacters(OwnedResponse):
    """All fully detailed characters returned for the explicitly authenticated owner."""

    characters: list[Character]


class OwnedCharacter(OwnedResponse):
    """Exactly one detailed owned character and its player identity."""

    character: Character


class EnkaResponse(Model):
    """Public Enka player information, provenance and upstream response lifetime."""

    meta: ResponseMeta
    uid: str
    player: Player
    ttl: int = 0
    region: str | None = None
    scope: Literal["featured_public"] = "featured_public"


class EnkaCharacters(EnkaResponse):
    """All public featured builds, which are a subset of the player's owned roster."""

    characters: list[Character]


class EnkaCharacter(EnkaResponse):
    """Exactly one detailed public featured character."""

    character: Character
