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
from time import perf_counter
from typing import Any

import aiohttp

from ..version import __version__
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
from .observability import HttpEvent, HttpObserver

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
        observer: HttpObserver | None = None,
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
        self.observer = observer
        self._semaphore = asyncio.Semaphore(concurrency)
        self._inflight: dict[str, asyncio.Task[dict[str, Any]]] = {}

    def event(
        self,
        name: str,
        provider: str = "",
        endpoint: str = "",
        *,
        duration: float | None = None,
        status: int | None = None,
        attempt: int | None = None,
        retry_after: float | None = None,
        retcode: int | None = None,
        error: str | None = None,
    ) -> None:
        event = HttpEvent(
            name=name,
            provider=provider,
            endpoint=endpoint,
            duration=duration,
            status=status,
            attempt=attempt,
            retry_after=retry_after,
            retcode=retcode,
            error=error,
        )
        if self.debug:
            logger.debug(
                "%s provider=%s endpoint=%s status=%s attempt=%s duration=%s "
                "retry_after=%s retcode=%s error=%s",
                event.name,
                event.provider,
                event.endpoint,
                event.status,
                event.attempt,
                event.duration,
                event.retry_after,
                event.retcode,
                event.error,
            )
        if self.observer is not None:
            try:
                self.observer(event)
            except Exception:
                logger.warning("HTTP observer callback failed")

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
            self.event("cache.miss", provider, endpoint)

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
        else:
            self.event("cache.coalesced", provider, endpoint)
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
        request_started = perf_counter()
        for attempt_index in range(self.max_retries + 1):
            attempt = attempt_index + 1
            attempt_started = perf_counter()
            status: int | None = None
            retry_after: float | None = None
            self.event("request.start", provider, endpoint, attempt=attempt)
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
                            delay = (
                                retry_after
                                if retry_after is not None
                                else 0.25 * 2**attempt_index
                            )
                            if attempt_index < self.max_retries and delay <= 10:
                                if status >= 500:
                                    self.event(
                                        "provider.unavailable",
                                        provider,
                                        endpoint,
                                        duration=perf_counter() - attempt_started,
                                        status=status,
                                        attempt=attempt,
                                    )
                                self.event(
                                    "request.retry",
                                    provider,
                                    endpoint,
                                    duration=perf_counter() - attempt_started,
                                    status=status,
                                    attempt=attempt,
                                    retry_after=retry_after,
                                )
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
                            self.event(
                                "request.complete",
                                provider,
                                endpoint,
                                duration=perf_counter() - request_started,
                                status=status,
                                attempt=attempt,
                            )
                            self.event(
                                "provider.available",
                                provider,
                                endpoint,
                                duration=perf_counter() - request_started,
                                status=status,
                                attempt=attempt,
                            )
                            return result
                await asyncio.sleep(delay + random.uniform(0, 0.05))
            except APIError as error:
                if isinstance(error, ResponseValidationError):
                    self.event(
                        "response.validation_error",
                        provider,
                        endpoint,
                        duration=perf_counter() - request_started,
                        status=error.status if error.status is not None else status,
                        attempt=attempt,
                        error=type(error).__name__,
                    )
                if error.status is None or error.status >= 500:
                    self.event(
                        "provider.unavailable",
                        provider,
                        endpoint,
                        duration=perf_counter() - request_started,
                        status=error.status if error.status is not None else status,
                        attempt=attempt,
                        error=type(error).__name__,
                    )
                self.event(
                    "request.error",
                    provider,
                    endpoint,
                    duration=perf_counter() - request_started,
                    status=error.status if error.status is not None else status,
                    attempt=attempt,
                    retry_after=error.retry_after if error.retry_after is not None else retry_after,
                    retcode=error.retcode,
                    error=type(error).__name__,
                )
                raise
            except (aiohttp.ClientError, TimeoutError) as error:
                if attempt_index == self.max_retries:
                    failure = (
                        RequestTimeoutError if isinstance(error, TimeoutError) else TransportError
                    )
                    self.event(
                        "provider.unavailable",
                        provider,
                        endpoint,
                        duration=perf_counter() - request_started,
                        status=status,
                        attempt=attempt,
                        error=failure.__name__,
                    )
                    self.event(
                        "request.error",
                        provider,
                        endpoint,
                        duration=perf_counter() - request_started,
                        status=status,
                        attempt=attempt,
                        error=failure.__name__,
                    )
                    raise failure(
                        "Provider request failed.", provider=provider, endpoint=endpoint
                    ) from None
                self.event(
                    "request.retry",
                    provider,
                    endpoint,
                    duration=perf_counter() - attempt_started,
                    status=status,
                    attempt=attempt,
                    error=type(error).__name__,
                )
                await asyncio.sleep(0.25 * 2**attempt_index)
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
