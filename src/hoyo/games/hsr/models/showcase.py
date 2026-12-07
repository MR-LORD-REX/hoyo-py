"""Owner roster and public Enka showcase response envelopes."""

from pydantic import Field

from ....core.models import Model, ResponseMeta
from .character import Character, Player


class OwnedShowcase(Model):
    """All fully detailed characters the explicitly authenticated owner exposes."""

    meta: ResponseMeta
    uid: str
    characters: list[Character]


class EnkaShowcase(Model):
    """Public featured character builds; not the owner's entire roster."""

    meta: ResponseMeta
    uid: str
    characters: list[Character]
    player: Player
    ttl: int = 0
    region: str | None = None
    scope: str = Field(default="featured_public", frozen=True)
