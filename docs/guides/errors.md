# Errors, logging and lifecycle

Catch `HoyoError` for the SDK boundary or a narrower type from `hoyo.errors`:

- `ConfigurationError`, `MissingCredentialsError`, `UIDMismatchError`,
  `UnsupportedRegionError`: fix local configuration before retrying.
- `AuthenticationError`, `VerificationRequiredError`: the caller must resolve
  the session or verification challenge. The SDK does not automate either.
- `RecordUnavailableError`: privacy, inaccessible data, or an absent record.
- `CharacterNotFoundError`: the requested character/form ID is absent from the
  accessible owner roster or public featured showcase.
- `RateLimitError`: inspect `retry_after`; `MaintenanceError`: provider maintenance.
- `TransportError`, `RequestTimeoutError`: network/timeout failure.
- `ResponseValidationError`: an unexpected envelope, JSON body or data schema.
- `MissingAssetError`, `AssetUpdateError`, `AssetError`: metadata problems.

HoYoLAB JSON `retcode` is checked even for HTTP 200. In particular, `-10001`
is kept as an API/signing failure rather than automatically labeled an expired
cookie. Errors preserve safe provider/endpoint/status/retcode fields, without
including response bodies, cookie values or target UIDs.

Identity verification methods return `success=False` for an invalid/missing
UID or rejected/mismatched owner credentials. Operational and schema errors
still raise; see [HSR verification](../games/hsr/models/profile.md#verification).

Only idempotent GET requests are used. HTTP 429/500/502/503/504 and transient
transport failures receive bounded retries (two by default). A `Retry-After`
larger than the ten-second automatic-wait cap raises immediately. Successful
results are cached by URL, target parameters, locale and opaque credential
identity; errors are not cached. Returned values are copied. Concurrent
identical requests share work; cancelling one waiter does not cancel others.

## Retryability

Retry or recovery guidance:

- `RateLimitError`: wait for `retry_after` when present, then retry with
  application-level backoff and traffic reduction.
- `MaintenanceError`, `TransportError` and `RequestTimeoutError`: retry only
  within an application deadline; repeated failures should trigger alerting or
  a temporary feature degradation.
- `AuthenticationError` and `VerificationRequiredError`: refresh or reauthorize
  the session through an operator/user flow; blind retries increase provider
  traffic and do not solve the problem.
- `RecordUnavailableError`, `CharacterNotFoundError` and configuration errors:
  correct the target or input instead of retrying unchanged.
- `ResponseValidationError`: preserve the safe error metadata and investigate a
  provider/schema change; do not retry indefinitely.

An outer retry wrapper should account for the SDK's own attempts so that a
single user operation does not multiply retry budgets unexpectedly. Missing or
inaccessible records must not be converted into zero progress.

## Freshness and deadlines

The constructor timeout applies to each attempt, not necessarily to the whole
operation including retries. Add an application-level deadline for user-facing
requests and use the cache guide's freshness rules when polling provider data.

Use a client in one async event loop. Default sessions use a stateless cookie
jar; each request receives only its own cookie pair. A borrowed `aiohttp`
session must use `DummyCookieJar()` and carry no default Cookie/Authorization
header. Borrowed sessions remain caller-owned. Always close clients or use
`async with`; close cancels remaining work and is idempotent.

Debug defaults to false. The SDK adds only a `NullHandler`; the application
chooses handlers and levels:

```python
import logging
from hoyo import Hoyo

logging.basicConfig(level=logging.DEBUG)
client = Hoyo.EnkaHSR(debug=True)
```

Safe event messages identify provider/endpoint/action without credentials,
raw response bodies or target URLs. Avoid logging `Credentials.as_cookies()`
or private build/progress payloads in your own application.
