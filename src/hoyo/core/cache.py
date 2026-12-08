"""Bounded copied-value TTL cache."""

from __future__ import annotations

import copy
import time
from collections import OrderedDict
from threading import RLock
from typing import Any, Protocol


class Cache(Protocol):
    """Small synchronous cache contract; keys are opaque strings."""

    def get(self, key: str) -> dict[str, Any] | None: ...
    def set(self, key: str, value: dict[str, Any], ttl: float) -> None: ...


class MemoryCache:
    """LRU/TTL cache that does not share mutable response objects with callers."""

    def __init__(self, max_size: int = 128) -> None:
        if max_size < 1:
            raise ValueError("max_size must be positive")
        self.max_size = max_size
        self._entries: OrderedDict[str, tuple[float, dict[str, Any]]] = OrderedDict()
        self._lock = RLock()

    def get(self, key: str) -> dict[str, Any] | None:
        """Return a copy of a live entry, removing an expired entry."""
        with self._lock:
            entry = self._entries.get(key)
            if entry is None:
                return None
            expires, value = entry
            if expires <= time.monotonic():
                del self._entries[key]
                return None
            self._entries.move_to_end(key)
            return copy.deepcopy(value)

    def set(self, key: str, value: dict[str, Any], ttl: float) -> None:
        """Store a copy for a positive TTL and evict LRU entries when full."""
        if ttl <= 0:
            return
        with self._lock:
            self._entries[key] = (time.monotonic() + ttl, copy.deepcopy(value))
            self._entries.move_to_end(key)
            while len(self._entries) > self.max_size:
                self._entries.popitem(last=False)

    def clear(self) -> None:
        """Remove all responses from this cache without closing any clients."""
        with self._lock:
            self._entries.clear()


class NullCache:
    """Disable response storage while retaining per-client request deduplication."""

    def get(self, key: str) -> dict[str, Any] | None:
        return None

    def set(self, key: str, value: dict[str, Any], ttl: float) -> None:
        pass


default_cache = MemoryCache()
