"""Async HTTP lifecycle, bounded retries, redacted events, and scoped caching."""

from __future__ import annotations

import asyncio
import copy
import hashlib
import json
import logging
import random
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from typing import Any

import aiohttp

from .cache import Cache, default_cache
from .errors import (
    APIError,
    ConfigurationError,
    MaintenanceError,
    RateLimitError,
    RecordUnavailableError,
    RequestTimeoutError,
    ResponseValidationError,
    TransportError,
)
from ..version import __version__

logger = logging.getLogger("hoyo.http")


class HttpClient:
    """Own a lazy session or borrow a stateless caller-owned aiohttp session."""

    def __init__(
        self,
        *,
        session: aiohttp.ClientSession | None = None,
        timeout: float = 20,
        cache: Cache | None = None,
        debug: bool = False,
        max_retries: int = 2,
        concurrency: int = 4,
    ) -> None:
        if timeout <= 0 or max_retries < 0 or concurrency < 1:
            raise ConfigurationError(
                "Timeout/concurrency must be positive and retries nonnegative."
            )
        self._session = session
        self._owns_session = session is None
        self._closed = False
        self.timeout = timeout
        self.max_retries = max_retries
        self.cache = cache if cache is not None else default_cache
        self.debug = debug
        self._semaphore = asyncio.Semaphore(concurrency)
        self._inflight: dict[str, asyncio.Task[dict[str, Any]]] = {}

    def event(self, name: str, provider: str = "", endpoint: str = "") -> None:
        if self.debug:
            logger.debug("%s provider=%s endpoint=%s", name, provider, endpoint)

    def session(self) -> aiohttp.ClientSession:
        if self._closed:
            raise ConfigurationError("This client is closed; create a new client.")
        if self._session is None:
            self._session = aiohttp.ClientSession(
                cookie_jar=aiohttp.DummyCookieJar(),
                timeout=aiohttp.ClientTimeout(total=self.timeout),
                headers={"User-Agent": f"hoyo-py/{__version__} (async Python data SDK)"},
            )
            self.event("session.open")
        if self._session.closed:
            raise ConfigurationError("The supplied session is closed.")
        if not isinstance(self._session.cookie_jar, aiohttp.DummyCookieJar):
            raise ConfigurationError("Borrowed sessions must use aiohttp.DummyCookieJar().")
        if (
            "Cookie" in self._session.headers
            or "Authorization" in self._session.headers
            or self._session.auth is not None
        ):
            raise ConfigurationError(
                "Borrowed sessions must not carry ambient authentication headers."
            )
        return self._session

    async def close(self) -> None:
        """Cancel this client's requests and close only its owned session."""
        if self._closed:
            return
        self._closed = True
        tasks = list(self._inflight.values())
        for task in tasks:
            task.cancel()
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)
        if self._owns_session and self._session is not None:
            await self._session.close()
        self.event("session.close")

    async def get_json(
        self,
        url: str,
        *,
        provider: str,
        endpoint: str,
        params: dict[str, str] | None = None,
        headers: dict[str, str] | None = None,
        cookies: dict[str, str] | None = None,
        identity: str = "public",
        ttl: float = 0,
        respect_ttl: bool = False,
    ) -> dict[str, Any]:
        """Fetch a JSON object with copied results and identity-scoped deduplication."""
        if self._closed:
            raise ConfigurationError("This client is closed; create a new client.")
        material = json.dumps(
            [url, params or {}, (headers or {}).get("x-rpc-language"), identity], sort_keys=True
        )
        key = hashlib.sha256(material.encode()).hexdigest()
        cached = self.cache.get(key)
        if cached is not None:
            self.event("cache.hit", provider, endpoint)
            return cached
        task = self._inflight.get(key)
        if task is None:

            async def request() -> dict[str, Any]:
                result = await self._request(url, provider, endpoint, params, headers, cookies)
                effective_ttl = ttl
                if respect_ttl:
                    reported = result.get("ttl", ttl)
                    effective_ttl = (
                        max(0, float(reported)) if isinstance(reported, (int, float)) else ttl
                    )
                if result.get("retcode", 0) == 0:
                    self.cache.set(key, result, effective_ttl)
                return result

            task = asyncio.create_task(request())
            self._inflight[key] = task

            def finished(completed: asyncio.Task[dict[str, Any]]) -> None:
                self._inflight.pop(key, None)
                if not completed.cancelled():
                    completed.exception()

            task.add_done_callback(finished)
        return copy.deepcopy(await asyncio.shield(task))

    async def _request(
        self,
        url: str,
        provider: str,
        endpoint: str,
        params: dict[str, str] | None,
        headers: dict[str, str] | None,
        cookies: dict[str, str] | None,
    ) -> dict[str, Any]:
        session = self.session()
        for attempt in range(self.max_retries + 1):
            self.event("request.start", provider, endpoint)
            try:
                async with self._semaphore:
                    async with session.get(
                        url,
                        params=params,
                        headers=headers,
                        cookies=cookies,
                        timeout=aiohttp.ClientTimeout(total=self.timeout),
                        allow_redirects=False,
                    ) as response:
                        status = response.status
                        retry_after = _retry_after(response.headers.get("Retry-After"))
                        if status == 429 or status in {500, 502, 503, 504}:
                            delay = retry_after if retry_after is not None else 0.25 * 2**attempt
                            if attempt < self.max_retries and delay <= 10:
                                self.event("request.retry", provider, endpoint)
                            else:
                                error: type[APIError] = (
                                    RateLimitError if status == 429 else TransportError
                                )
                                if provider == "enka" and status == 503:
                                    error = MaintenanceError
                                raise error(
                                    "Provider temporarily unavailable.",
                                    provider=provider,
                                    endpoint=endpoint,
                                    status=status,
                                    retry_after=retry_after,
                                )
                        elif status == 404:
                            raise RecordUnavailableError(
                                "Target record not found.",
                                provider=provider,
                                endpoint=endpoint,
                                status=status,
                            )
                        elif not 200 <= status < 300:
                            raise TransportError(
                                "Unexpected HTTP response.",
                                provider=provider,
                                endpoint=endpoint,
                                status=status,
                            )
                        else:
                            chunks: list[bytes] = []
                            size = 0
                            async for chunk in response.content.iter_chunked(65536):
                                size += len(chunk)
                                if size > 32 * 1024 * 1024:
                                    raise ResponseValidationError(
                                        "Response exceeded 32 MiB.",
                                        provider=provider,
                                        endpoint=endpoint,
                                        status=status,
                                    )
                                chunks.append(chunk)
                            try:
                                result: Any = json.loads(b"".join(chunks))
                            except (ValueError, UnicodeError):
                                raise ResponseValidationError(
                                    "Provider returned invalid JSON.",
                                    provider=provider,
                                    endpoint=endpoint,
                                    status=status,
                                ) from None
                            if not isinstance(result, dict):
                                raise ResponseValidationError(
                                    "Expected a JSON object.",
                                    provider=provider,
                                    endpoint=endpoint,
                                    status=status,
                                )
                            self.event("request.complete", provider, endpoint)
                            return result
                await asyncio.sleep(delay + random.uniform(0, 0.05))
            except (aiohttp.ClientError, TimeoutError) as error:
                if attempt == self.max_retries:
                    failure = (
                        RequestTimeoutError if isinstance(error, TimeoutError) else TransportError
                    )
                    raise failure(
                        "Provider request failed.", provider=provider, endpoint=endpoint
                    ) from None
                await asyncio.sleep(0.25 * 2**attempt)
        raise AssertionError("Unreachable retry state")


def _retry_after(value: str | None) -> float | None:
    if value is None:
        return None
    try:
        return max(0.0, float(value))
    except ValueError:
        try:
            return max(0.0, (parsedate_to_datetime(value) - datetime.now(UTC)).total_seconds())
        except (ValueError, TypeError, OverflowError):
            return None
