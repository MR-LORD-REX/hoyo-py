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
    """Provider URLs for matching versions of one image.

    Attributes:
        hoyolab: Image URL observed in a HoYoLAB response, if available.
        enka: Matching image URL from Enka metadata, if available.
        prefer: Provider to try first when resolving preferred_url.
        preferred_url: Preferred URL, falling back to the other provider or None.
    """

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
    """Safe structured information about partial or unavailable data.

    Attributes:
        code: Stable issue category, usually an SDK error or parser issue name.
        message: Human-readable explanation with private payloads omitted.
        endpoint: Provider route associated with the issue, when known.
        retcode: Provider application-level response code, when supplied.
    """

    code: str
    message: str
    endpoint: str | None = None
    retcode: int | None = None


class ResponseMeta(Model):
    """Provenance attached to normalized responses.

    fetched_at marks model construction, including reconstruction from cached
    transport data. Prefer native observation timestamps for freshness checks.

    Attributes:
        provider: Provider that supplied the response: hoyolab or enka.
        language: Language used to localize provider-supplied text.
        fetched_at: UTC time this normalized model was constructed, not an upstream observation time.
        schema_version: Version of the library's normalized response schema.
        issues: Known partial-data or enrichment issues attached to the response.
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

    Attributes:
        uid: HSR game UID; it is distinct from a HoYoLAB account ID.
        nickname: In-game player name, if returned by the provider.
        level: Player Trailblaze level, if returned.
        region: Provider server identifier for this game UID.
        region_name: Provider's display name for the server, if available.
        profile_icon: Personal avatar image URL, if available.
        background_image: Personal profile background URL, if available.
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
    """Identity verification outcome; operational failures still raise typed errors.

    Attributes:
        success: Whether the requested UID or owner credentials were verified.
        player: Provider-specific player data on success; otherwise None.
        issue: Safe explanation for a negative verification result, if available.
    """

    success: bool
    player: VerifiedPlayer | None = None
    issue: Issue | None = None
