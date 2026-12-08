"""Owner roster and public featured-build response envelopes."""

from typing import Literal

from ....core.models import Model, PlayerInfo, ResponseMeta
from .character import Character, Player


class OwnedResponse(Model):
    """Common envelope for private HoYoLAB character responses.

    Attributes:
        meta: Provider, language, normalization time, and known response issues.
        uid: HSR game UID selected for this owner request.
        player: Public-safe identity and personal artwork resolved for this UID.
    """

    meta: ResponseMeta
    uid: str
    player: PlayerInfo


class OwnedCharacters(OwnedResponse):
    """Detailed builds returned for the explicitly authenticated owner.

    Attributes:
        characters: Owned character builds included in the HoYoLAB response.
    """

    characters: list[Character]


class OwnedCharacter(OwnedResponse):
    """One detailed owned character and its player identity.

    Attributes:
        character: The exact requested build selected from the owner roster.
    """

    character: Character


class EnkaResponse(Model):
    """Common envelope for public Enka showcase responses.

    Attributes:
        meta: Provider, language, normalization time, and known response issues.
        uid: HSR game UID requested from Enka.
        player: Public player profile returned by Enka.
        ttl: Upstream cache lifetime in seconds; zero means Enka supplied no usable TTL.
        region: Enka region label, if supplied.
        scope: Fixed marker that the data represents the public featured showcase.
    """

    meta: ResponseMeta
    uid: str
    player: Player
    ttl: int = 0
    region: str | None = None
    scope: Literal["featured_public"] = "featured_public"


class EnkaCharacters(EnkaResponse):
    """Public featured builds, which may be only part of the owned roster.

    Attributes:
        characters: Detailed builds visible in the public Enka showcase.
    """

    characters: list[Character]


class EnkaCharacter(EnkaResponse):
    """One detailed character selected from the public Enka showcase.

    Attributes:
        character: The exact requested build selected from the featured showcase.
    """

    character: Character
