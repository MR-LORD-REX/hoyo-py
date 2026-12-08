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
    """Availability wrapper for one optional profile section.

    A section can report no play or provider failure without turning missing data into zeroes.

    Attributes:
        status: Whether data is available, not played, inaccessible, or failed.
        data: Typed section data when available; otherwise None.
        issue: Safe explanation for an unavailable or failed section, if present.
    """

    status: Literal["available", "not_played", "unavailable", "failed"]
    data: SectionData | None = None
    issue: Issue | None = None


class EndgameSummary(Model):
    """Period-specific clear summary, not a claimed lifetime maximum.

    Attributes:
        stars: Stars earned in the selected period.
        extra_stars: Additional mode-specific stars reported for the period.
        best_floor: Provider label for the best cleared floor or stage.
        best_floor_id: Identifier of that floor or stage, when supplied.
        battles: Number of battles reported for the selected period.
        schedule: Whether the summary is for the current or previous schedule.
        schedule_id: Upstream schedule identifier, when supplied.
    """

    stars: int
    extra_stars: int
    best_floor: str
    best_floor_id: int | None
    battles: int
    schedule: Schedule
    schedule_id: int | None


class Info(Model):
    """Public HoYoLAB player identity, overview, and endgame summaries.

    The profile image fields repeat the corresponding URLs on player for convenience.

    Attributes:
        meta: Provider, language, normalization time, and known response issues.
        uid: Target HSR game UID.
        region: Server identifier selected for this target.
        player: Player identity and personal artwork resolved by HoYoLAB.
        profile_icon: Player profile icon URL, or None if unavailable.
        background_image: Player profile background URL, or None if unavailable.
        overview: Public account counts and progress labels.
        moc: Memory of Chaos summary and availability state.
        pure_fiction: Pure Fiction summary and availability state.
        shadow: Apocalyptic Shadow summary and availability state.
        anomaly: Anomaly Arbitration summary and availability state.
        currency_wars: Currency Wars brief and availability state.
    """

    meta: ResponseMeta
    uid: str
    region: str
    player: PlayerInfo
    profile_icon: str | None = None
    background_image: str | None = None
    overview: Overview
    moc: Section[EndgameSummary]
    pure_fiction: Section[EndgameSummary]
    shadow: Section[EndgameSummary]
    anomaly: Section[AnomalySummary]
    currency_wars: Section[CurrencyWarsBrief]


class Profile(Info):
    """Owner profile containing all Info fields and the compact owned roster.

    Attributes:
        characters: Compact entries for characters in the owner roster, not detailed builds.
    """

    characters: list[CharacterSummary]


class EnkaProfile(EnkaResponse):
    """Public Enka profile with the shared showcase envelope and compact character entries.

    Attributes:
        characters: Compact entries for featured characters, not the full owned roster.
    """

    characters: list[CharacterSummary]
