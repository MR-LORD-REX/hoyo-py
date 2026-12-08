"""Centralized safe exceptions without provider bodies or credentials."""

from __future__ import annotations


class HoyoError(Exception):
    """Base class for all SDK failures."""


class ConfigurationError(HoyoError, ValueError):
    """Configuration is missing, ambiguous, or invalid."""


class MissingCredentialsError(ConfigurationError):
    """A complete credential pair or explicit private credentials is missing."""


class UIDMismatchError(ConfigurationError):
    """Explicit owner UID declarations disagree."""


class UnsupportedRegionError(ConfigurationError):
    """A UID's server cannot be inferred or is unsupported."""


class CharacterNotFoundError(HoyoError, LookupError):
    """A valid character ID is absent from the accessible roster or showcase."""

    def __init__(self, character_id: int, *, provider: str) -> None:
        self.character_id = character_id
        self.provider = provider
        super().__init__(f"Character {character_id} is not present in the accessible characters.")


class APIError(HoyoError):
    """Upstream failure with safe provider, endpoint, status, retcode and retry metadata."""

    def __init__(
        self,
        message: str,
        *,
        provider: str = "hoyolab",
        endpoint: str = "",
        status: int | None = None,
        retcode: int | None = None,
        retry_after: float | None = None,
    ) -> None:
        super().__init__(message)
        self.provider = provider
        self.endpoint = endpoint
        self.status = status
        self.retcode = retcode
        self.retry_after = retry_after


class TransportError(APIError):
    """Network or HTTP transport failure."""


class RequestTimeoutError(TransportError):
    """The configured request deadline elapsed."""


class RateLimitError(APIError):
    """The provider requested a slower request rate."""


class AuthenticationError(APIError):
    """The provider rejected the authentication credentials."""


class VerificationRequiredError(APIError):
    """Interactive verification is required; the SDK does not bypass it."""


class RecordUnavailableError(APIError):
    """The record is inaccessible in this account/target context."""


class ResponseValidationError(APIError):
    """A response could not be decoded or validated."""


class MaintenanceError(APIError):
    """The provider is temporarily unavailable for maintenance."""


class AssetError(HoyoError):
    """An asset snapshot could not be used."""


class MissingAssetError(AssetError):
    """Required metadata is missing; update the snapshot before retrying."""

    def __init__(self, table: str, identifier: str, version: str = "unknown") -> None:
        self.table, self.identifier, self.version = table, identifier, version
        super().__init__(
            f"Missing HSR asset in {table} (ID {identifier}, snapshot {version}); "
            "call update_assets() or explicitly select BEST_EFFORT parsing."
        )


class AssetUpdateError(AssetError):
    """Downloading or validating a replacement snapshot failed."""
