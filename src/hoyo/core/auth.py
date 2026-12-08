"""Credentials and immutable per-request identities."""

from __future__ import annotations

import hashlib
import hmac
import secrets
from collections.abc import Mapping
from dataclasses import dataclass, field

from pydantic import BaseModel, ConfigDict, Field, SecretStr, ValidationError, field_validator

from .errors import ConfigurationError, MissingCredentialsError, UIDMismatchError

_IDENTITY_KEY = secrets.token_bytes(32)


def validate_uid(value: int | str) -> str:
    """Normalize a 9/10-digit game UID without exposing it in errors."""
    normalized = str(value).strip()
    if isinstance(value, bool) or not normalized.isascii() or not normalized.isdigit():
        raise ConfigurationError("A game UID must contain only ASCII digits.")
    if len(normalized) not in (9, 10):
        raise ConfigurationError("An HSR game UID must contain 9 or 10 digits.")
    return normalized


class Credentials(BaseModel):
    """A masked HoYoLAB cookie pair with an optional asserted owner game UID.

    ``game_uid`` is metadata, not a cookie. The account ID and game UID differ.
    Secrets remain masked in representations and Pydantic JSON serialization.

    Attributes:
        ltoken_v2: HoYoLAB authentication cookie, stored as a masked secret.
        ltuid_v2: HoYoLAB account identifier cookie, stored as a masked secret.
        game_uid: Optional asserted HSR game UID owned by this cookie account.
    """

    model_config = ConfigDict(frozen=True, extra="forbid", hide_input_in_errors=True)
    ltoken_v2: SecretStr = Field(repr=False)
    ltuid_v2: SecretStr = Field(repr=False)
    game_uid: str | None = Field(default=None, repr=False)

    @field_validator("ltoken_v2", "ltuid_v2")
    @classmethod
    def nonempty_secret(cls, value: SecretStr) -> SecretStr:
        if not value.get_secret_value().strip():
            raise ValueError("Cookie values cannot be empty.")
        if any(character in value.get_secret_value() for character in "\r\n;"):
            raise ValueError("Cookie values contain invalid delimiters.")
        return value

    @field_validator("game_uid", mode="before")
    @classmethod
    def normalize_game_uid(cls, value: int | str | None) -> str | None:
        return None if value is None else validate_uid(value)

    def as_cookies(self) -> dict[str, str]:
        """Explicitly reveal the cookies for HTTP use; never log this result."""
        return {
            "ltoken_v2": self.ltoken_v2.get_secret_value(),
            "ltuid_v2": self.ltuid_v2.get_secret_value(),
        }

    @property
    def identity(self) -> str:
        """Process-local opaque cache partition, not a reusable credential hash."""
        content = "\0".join(self.as_cookies().values()).encode()
        return hmac.new(_IDENTITY_KEY, content, hashlib.sha256).hexdigest()


CookieInput = Credentials | Mapping[str, str]


def coerce_credentials(value: CookieInput | None) -> Credentials:
    """Validate explicit cookies without any environment/default fallback."""
    if value is None:
        raise MissingCredentialsError("Explicit private_cookies are required for this method.")
    if isinstance(value, Credentials):
        return value
    try:
        return Credentials.model_validate(dict(value))
    except (ValidationError, TypeError, ValueError):
        raise MissingCredentialsError(
            "Supply a valid ltoken_v2 and ltuid_v2 cookie pair."
        ) from None


def check_owner(credentials: Credentials, uid: str) -> None:
    """Check declared ownership; the provider still enforces actual ownership."""
    if credentials.game_uid is not None and credentials.game_uid != uid:
        raise UIDMismatchError("Declared private account UID differs from the requested owner.")


@dataclass(frozen=True)
class RequestIdentity:
    """Immutable credentials and target for one request."""

    uid: str = field(repr=False)
    server: str
    credentials: Credentials = field(repr=False)
