"""Public record summaries and compact owner/Enka roster profiles."""

from typing import Generic, Literal, TypeVar

from ....core.models import Issue, Model, PlayerInfo, ResponseMeta
from ..enums import Schedule
from .character import CharacterSummary
from .characters import EnkaResponse
from .endgame import AnomalySummary, CurrencyWarsBrief
from .progress import Overview

SectionData = TypeVar("SectionData")


class Section(Model, Generic[SectionData]):
    """A successful, empty, inaccessible, or failed profile section."""

    status: Literal["available", "not_played", "unavailable", "failed"]
    data: SectionData | None = None
    issue: Issue | None = None


class EndgameSummary(Model):
    """Period-specific clear summary, not a claimed lifetime maximum."""

    stars: int
    extra_stars: int
    best_floor: str
    best_floor_id: int | None
    battles: int
    schedule: Schedule
    schedule_id: int | None


class Info(Model):
    """Public overview and mode summaries without an assumed player nickname or level."""

    meta: ResponseMeta
    uid: str
    region: str
    profile_icon: str | None = None
    background_image: str | None = None
    overview: Overview
    moc: Section[EndgameSummary]
    pure_fiction: Section[EndgameSummary]
    shadow: Section[EndgameSummary]
    anomaly: Section[AnomalySummary]
    currency_wars: Section[CurrencyWarsBrief]


class Profile(Info):
    """Owner info plus a verified player identity and the entire compact owned roster."""

    player: PlayerInfo
    characters: list[CharacterSummary]


class EnkaProfile(EnkaResponse):
    """Public Enka player and compact featured characters, without calculated builds."""

    characters: list[CharacterSummary]
