"""Bounded copied-value TTL cache."""

from __future__ import annotations

import copy
import time
from collections import OrderedDict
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

    def get(self, key: str) -> dict[str, Any] | None:
        """Return a copy of a live entry, removing an expired entry."""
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
        self._entries[key] = (time.monotonic() + ttl, copy.deepcopy(value))
        self._entries.move_to_end(key)
        while len(self._entries) > self.max_size:
            self._entries.popitem(last=False)
