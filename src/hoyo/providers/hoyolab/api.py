"""Signed HoYoLAB requests and explicit retcode validation."""

from __future__ import annotations

from typing import Any

from ...core.auth import RequestIdentity
from ...core.errors import (
    APIError,
    AuthenticationError,
    RecordUnavailableError,
    ResponseValidationError,
    VerificationRequiredError,
)
from ...core.http import HttpClient
from ...core.locale import Language
from .endpoints import HoYoLABEndpoint
from .signing import record_headers


class HoYoLABAPI:
    """Provider envelope handling, independent of HSR model parsing."""

    def __init__(self, http: HttpClient, language: Language) -> None:
        self.http, self.language = http, language

    async def fetch(
        self,
        endpoint: HoYoLABEndpoint,
        identity: RequestIdentity,
        extra: dict[str, str] | None = None,
        *,
        ttl: float | None = None,
    ) -> dict[str, Any]:
        """Return only successful data; never replace failures with empty dictionaries."""
        params = (
            {"role_id": identity.uid, "server": identity.server} if endpoint.include_role else {}
        )
        response = await self.http.get_json(
            endpoint.url,
            provider="hoyolab",
            endpoint=endpoint.path,
            params={**params, **(extra or {})},
            headers=record_headers(self.language),
            cookies=identity.credentials.as_cookies(),
            identity=identity.credentials.identity,
            ttl=endpoint.ttl if ttl is None else ttl,
        )
        code = response.get("retcode")
        if not isinstance(code, int):
            self.http.event(
                "response.validation_error",
                "hoyolab",
                endpoint.path,
                status=200,
                error="ResponseValidationError",
            )
            raise ResponseValidationError("Missing HoYoLAB retcode.", endpoint=endpoint.path)
        if code != 0:
            error: type[APIError] = APIError
            if code in {-100, 10001, -10002}:
                error = AuthenticationError
            elif code in {1034, 10035}:
                error = VerificationRequiredError
            elif code in {10104, 10102, 1008}:
                error = RecordUnavailableError
            self.http.event(
                "provider.error",
                "hoyolab",
                endpoint.path,
                status=200,
                retcode=code,
                error=error.__name__,
            )
            raise error(
                "HoYoLAB rejected the record request.",
                endpoint=endpoint.path,
                status=200,
                retcode=code,
            )
        data = response.get("data")
        if not isinstance(data, dict):
            self.http.event(
                "response.validation_error",
                "hoyolab",
                endpoint.path,
                status=200,
                error="ResponseValidationError",
            )
            raise ResponseValidationError(
                "HoYoLAB success response has no data object.", endpoint=endpoint.path
            )
        return data
