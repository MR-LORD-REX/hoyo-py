"""Secret-free events emitted by SDK HTTP and asset operations."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class HttpEvent:
    """One safe observation from a client request, cache, or asset lifecycle.

    Attributes:
        name: Stable event name such as ``request.complete`` or ``cache.hit``.
        provider: Provider label, usually ``hoyolab``, ``enka``, or ``assets``.
        endpoint: Stable SDK endpoint label; request parameters are never included.
        duration: Elapsed seconds for the operation, when measured.
        status: HTTP status code, when a response was received.
        attempt: One-based HTTP attempt number, including retries.
        retry_after: Parsed provider retry delay in seconds, when available.
        retcode: Provider application-level return code, when available.
        error: Exception class name only; exception messages and payloads are omitted.
    """

    name: str
    provider: str = ""
    endpoint: str = ""
    duration: float | None = None
    status: int | None = None
    attempt: int | None = None
    retry_after: float | None = None
    retcode: int | None = None
    error: str | None = None


HttpObserver = Callable[[HttpEvent], None]
