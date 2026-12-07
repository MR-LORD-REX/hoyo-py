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
from .signing import record_headers

BASE_URL = "https://sg-act-public-api.hoyolab.com/event/game_record/hkrpg/api/"


class HoYoLABAPI:
    """Provider envelope handling, independent of HSR model parsing."""

    def __init__(self, http: HttpClient, language: Language) -> None:
        self.http, self.language = http, language

    async def fetch(
        self,
        endpoint: str,
        identity: RequestIdentity,
        extra: dict[str, str] | None = None,
        *,
        ttl: float = 30,
    ) -> dict[str, Any]:
        """Return only successful data; never replace failures with empty dictionaries."""
        response = await self.http.get_json(
            BASE_URL + endpoint,
            provider="hoyolab",
            endpoint=endpoint,
            params={"role_id": identity.uid, "server": identity.server, **(extra or {})},
            headers=record_headers(self.language),
            cookies=identity.credentials.as_cookies(),
            identity=identity.credentials.identity,
            ttl=ttl,
        )
        code = response.get("retcode")
        if not isinstance(code, int):
            raise ResponseValidationError("Missing HoYoLAB retcode.", endpoint=endpoint)
        if code != 0:
            error: type[APIError] = APIError
            if code in {-100, 10001, -10002}:
                error = AuthenticationError
            elif code in {1034, 10035}:
                error = VerificationRequiredError
            elif code in {10104, 10102, 1008}:
                error = RecordUnavailableError
            raise error(
                "HoYoLAB rejected the record request.", endpoint=endpoint, status=200, retcode=code
            )
        data = response.get("data")
        if not isinstance(data, dict):
            raise ResponseValidationError(
                "HoYoLAB success response has no data object.", endpoint=endpoint
            )
        return data
