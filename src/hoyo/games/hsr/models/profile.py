"""Concise public profile composition with explicit per-section availability."""

from typing import Generic, Literal, TypeVar

from ....core.models import Issue, Model, ResponseMeta
from ..enums import Schedule
from .endgame import AnomalySummary, CurrencyWarsBrief
from .progress import Overview, Role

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


class Profile(Model):
    """Public overview plus independently available mode summaries."""

    meta: ResponseMeta
    role: Role
    overview: Overview
    moc: Section[EndgameSummary]
    pure_fiction: Section[EndgameSummary]
    shadow: Section[EndgameSummary]
    anomaly: Section[AnomalySummary]
    currency_wars: Section[CurrencyWarsBrief]
