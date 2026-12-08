# Response caching

Caching is enabled automatically. Importing `hoyo` creates one bounded
`default_cache` containing only response data; HTTP sessions are created lazily
by clients. Clients in the same process reuse this cache across async context
managers. Closing a client closes its owned session and leaves cached data intact.

The default memory cache holds up to 128 responses with TTL and LRU eviction.
Responses are copied on both storage and retrieval, so editing one result does
not change another caller's data. Keys separate URLs, request parameters,
upstream language and credential identity. Explicit owner cookies are still
required on every owner call, including cache hits.

Enka profile, single-character, all-character and UID verification methods reuse
one raw response for a UID. The upstream TTL is honored. HoYoLAB methods reuse
the record card, index and detailed roster independently: choosing a detailed
character after a compact profile can require the first detailed-roster request.
Subsequent selections reuse it until its TTL expires.

## Custom caches

Pass a cache object to the client constructor used by the async context manager:

```python
from hoyo import Hoyo, MemoryCache

responses = MemoryCache(max_size=256)


async def inspect(uid: str) -> None:
    async with Hoyo.EnkaHSR(cache=responses) as client:
        profile = await client.fetch_profile(uid)
        if profile.characters:
            result = await client.fetch_character(uid, profile.characters[0].id)
            print(result.character.name)
```

The `Cache` protocol requires synchronous `get(key)` and `set(key, value, ttl)`
methods. Custom implementations should preserve TTL, isolation and copied-value
semantics. An asynchronous backend needs an adapter; it cannot be passed as a
synchronous cache directly.

## Fresh responses and lifetime

Pass `NullCache()` to disable stored responses for a client. Its concurrent
identical requests can still share one in-flight request. Use `responses.clear()`
or `default_cache.clear()` to remove all entries from that memory cache.

The default cache is local to one process. Separate server workers have separate
stores. In-flight request deduplication and HTTP session ownership stay within
each client; overlapping cache misses in different clients can make separate
requests. Keep a client open for a server's async lifespan when that matters.

::: hoyo.core.cache.Cache

::: hoyo.core.cache.MemoryCache

::: hoyo.core.cache.NullCache
