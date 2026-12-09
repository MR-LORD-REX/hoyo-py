# Production deployment

This page describes the operational boundaries of `hoyo-py` when it is used by
a service, bot or scheduled worker. The library is currently a beta release;
provider behavior, response models and supported coverage can change before a
stable compatibility policy is declared.

## Readiness checklist

Before putting the library behind user traffic:

- Pin the library and dependency versions in the application environment.
- Decide whether cached data is acceptable for each endpoint and use an explicit
  cache policy rather than relying on default freshness assumptions.
- Preload HSR metadata assets during deployment instead of downloading them on a
  user request.
- Configure application-level metrics for provider failures, latency, retries,
  cache behavior and partial responses.
- Run a deliberate live smoke check outside public CI with sanitized output.
- Define an operator path for expired cookies, verification challenges, provider
  maintenance and upstream schema changes.

## Client lifecycle

Keep one client open for the lifetime of an asynchronous worker or application
component that uses it. Prefer the async context manager so an SDK-owned
`aiohttp` session is closed reliably:

```python
async with Hoyo.EnkaHSR(cache=responses) as client:
    profile = await client.fetch_profile(uid)
```

Do not create a client for every request unless the application deliberately
accepts a new session and connection pool for every operation. A borrowed
`aiohttp` session remains owned by the caller and must use the restrictions in
[errors, logging and lifecycle](errors.md).

## Secrets and ownership

HoYoLAB cookies are bearer-like session credentials. Store them in a secret
manager or protected runtime configuration, not in source control, logs, issue
reports or ordinary request traces. The `.env` mechanism is convenient for
local development; production deployments should inject a complete cookie pair
through their secret-management system.

Owner methods require explicit `private_cookies` on every call, including cache
hits. The SDK does not renew cookies, solve verification challenges or infer
that a general account owns a target UID. Handle rotation, expiry and
interactive verification in the surrounding application.

## Cache policy

The default cache is an in-memory store local to one process. It is useful for a
single worker, but it is not a shared cache for a multi-worker deployment. A
custom cache must preserve TTL, copied-value isolation and credential/target
separation; see [response caching](../reference/caching.md).

Choose the policy per use case:

- Use the default cache for ordinary repeated reads within one worker.
- Use `NullCache()` for freshness-sensitive checks where stored responses are
  not acceptable.
- Use a carefully reviewed application-owned cache adapter when multiple workers
  need shared public results. Private response keys use a process-local
  credential identity and therefore do not share cache hits across workers.
  Do not put raw cookie values in cache keys or values.
- Treat cache TTL as a local reuse window, not a guarantee that the provider's
  data is current. Prefer native provider timestamps when a model exposes them.

## HSR asset lifecycle

Enka and some detailed build parsing require the HSR metadata snapshot. A cold
`AssetStore` can perform a network download during the first applicable fetch;
that makes a user request depend on GitHub availability and asset validation.

Preload the snapshot during deployment or application startup with
`load_assets()`. Persist the configured asset directory so each worker can load
the same snapshot without refreshing it:

```python
from hoyo import AssetStore, Hoyo


async with Hoyo.EnkaHSR(asset_store=AssetStore(".cache/hsr")) as client:
    assets = await client.load_assets()
    print(assets.version, assets.source, assets.stale)
```

Use `refresh=True` for an intentional refresh. With the default
`allow_stale=True`, a failed refresh keeps a previously validated snapshot
available and returns `stale=True`; a corrupt snapshot is never used as
fallback. When requesting a refresh, set `allow_stale=False` if startup must
fail unless that refresh succeeds. Avoid having every worker refresh the same
snapshot at startup. Keep
`AssetPolicy.STRICT` when complete enrichment is required; choose
`BEST_EFFORT` only when the application can explain and handle partial
character data.

## Timeouts and retries

The SDK retries only idempotent GET requests for selected transient HTTP and
transport failures. The default is two retries after the first attempt, with a
per-attempt timeout; the total wall-clock time can therefore exceed one timeout
period. Add an application-level deadline around user-facing work and avoid an
outer retry loop that multiplies the SDK retry budget.

The in-flight concurrency bound is per client. Coordinate request volume across
clients and workers in the application; the SDK does not provide a shared
per-provider rate limiter or circuit breaker.

Do not blindly retry authentication failures, verification challenges, missing
records, configuration errors or response-validation errors. Respect
`RateLimitError.retry_after`; if the provider asks for a delay beyond the SDK's
automatic wait cap, schedule a later attempt in the application instead.

## Observability

Pass `observer=` to either client to receive typed `HttpEvent` records for
requests, retries, cache activity, provider availability, validation failures
and asset loading. `debug=True` sends the same safe event details through the
`hoyo` logger. The callback runs synchronously on the event loop, so keep it
fast and non-blocking; callback exceptions are contained by the SDK.

Each event includes a stable name, provider and endpoint, with duration, status,
attempt, retry delay, provider return code and exception class when available.
No request URL, parameters, UID, credentials, body or exception message is
included. Common names include `request.complete`, `request.retry`,
`request.error`, `provider.available`, `provider.unavailable`, `provider.error`,
`response.validation_error`, `cache.hit`, `cache.miss` and `assets.load.*`.
Completed request duration covers the full retry sequence; retry events report
the individual attempt duration. Forward the event fields to the application's
metrics or tracing system:

```python
from hoyo import Hoyo, HttpEvent


def observe(event: HttpEvent) -> None:
    metrics.record(
        name=event.name,
        provider=event.provider,
        endpoint=event.endpoint,
        duration=event.duration,
        status=event.status,
        attempt=event.attempt,
        retry_after=event.retry_after,
        retcode=event.retcode,
        error=event.error,
    )


async with Hoyo.EnkaHSR(observer=observe) as client:
    await client.fetch_profile(uid)
```

Never record cookie values, private response bodies or unredacted owner data.
Use request correlation IDs in the application rather than adding credentials
or target-sensitive payloads to logs.

## Live validation and incidents

Offline fixtures protect parsing and model behavior, but they cannot prove that
the unofficial provider routes, signing inputs or upstream availability still
work. Keep a restricted live smoke job or operator command with dedicated test
credentials, sanitized output and alerting. Run it after dependency/provider
changes and before releases when operationally appropriate.

When a provider changes behavior, first capture the safe provider, endpoint,
status, `retcode`, model issue codes and asset revision. Do not attach cookies
or raw private payloads to an issue. Temporarily reduce traffic or disable the
affected feature rather than treating missing records as zero progress.

## Upgrade policy

Review the changelog, generated model documentation and support matrix before
upgrading. Beta releases do not promise full backward compatibility. Pin a known
working version, rehearse rollback, and promote upgrades only after the normal
offline validation suite and an appropriate live smoke check pass.
