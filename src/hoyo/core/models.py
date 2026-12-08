"""Shared response, image-source, and availability models."""

from __future__ import annotations

from datetime import UTC, datetime
from enum import StrEnum
from typing import Any, Generic, Literal, TypeVar

from pydantic import BaseModel, ConfigDict, Field, computed_field, model_validator

from .locale import Language


class Model(BaseModel):
    """Typed model retaining unknown upstream additions in model_extra."""

    model_config = ConfigDict(populate_by_name=True, extra="allow", hide_input_in_errors=True)

    @model_validator(mode="before")
    @classmethod
    def _discard_computed_inputs(cls, value: Any) -> Any:
        if isinstance(value, dict) and cls.model_computed_fields:
            return {
                key: item for key, item in value.items() if key not in cls.model_computed_fields
            }
        return value


class AssetPolicy(StrEnum):
    """Required-asset failure policy; partial results are always explicit."""

    STRICT = "strict"
    BEST_EFFORT = "best_effort"


class IconSources(Model):
    """Verified URLs for one image variant; missing alternatives remain None."""

    hoyolab: str | None = None
    enka: str | None = None
    prefer: Literal["hoyolab", "enka"] = "hoyolab"

    @computed_field
    @property
    def preferred_url(self) -> str | None:
        """Preferred provider's URL, falling back to an available alternative."""
        return (
            (self.hoyolab or self.enka) if self.prefer == "hoyolab" else (self.enka or self.hoyolab)
        )


class Issue(Model):
    """Safe structured information about partial or unavailable data."""

    code: str
    message: str
    endpoint: str | None = None
    retcode: int | None = None


class ResponseMeta(Model):
    """Provenance attached to normalized responses.

    fetched_at marks model construction, including reconstruction from cached
    transport data. Prefer native observation timestamps for freshness checks.
    """

    provider: Literal["hoyolab", "enka"]
    language: Language
    fetched_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    schema_version: int = 1
    issues: list[Issue] = Field(default_factory=list)


class PlayerInfo(Model):
    """Game identity and personal artwork, without account IDs or credentials.

    region is the API server value; region_name is the provider's display label.
    Missing or empty personal artwork is represented by None.
    """

    uid: str
    nickname: str | None = None
    level: int | None = None
    region: str | None = None
    region_name: str | None = None
    profile_icon: str | None = None
    background_image: str | None = None


VerifiedPlayer = TypeVar("VerifiedPlayer")


class VerificationResult(Model, Generic[VerifiedPlayer]):
    """Identity verification outcome; operational failures still raise typed errors."""

    success: bool
    player: VerifiedPlayer | None = None
    issue: Issue | None = None
