# Shared response metadata

Response wrappers contain `ResponseMeta` with provider, requested language,
schema version, normalization timestamp and partial-data issues. `fetched_at`
currently marks model construction time; transport-cache hits can reconstruct
models from older payloads. Use native `observed_at` or `server_time` fields
when available to determine upstream observation time, and treat a response
without such a field as having an unknown provider observation timestamp.

The distinction matters for polling and user-facing freshness labels:

- `fetched_at`: when this Python model was normalized;
- `observed_at`: when the provider says the underlying owner snapshot was seen;
- `server_time`: the provider clock accompanying a calendar or schedule payload.

These timestamps are not interchangeable. A cached model may have a recent
`fetched_at` while its provider data is older.

Shared models retain unknown upstream fields in `model_extra`. Fields with
renamed human-friendly attributes accept both their normalized name and the
upstream alias. `model_dump()` uses normalized names unless `by_alias=True` is
requested. Computed properties are serialized and recalculated on read-back.
The frozen Credentials model instead forbids unexpected fields.

Unknown fields are retained for forward compatibility, not treated as a stable
public contract. Applications should use documented attributes for business
logic and monitor `model_extra` or response issue data when detecting upstream
schema drift.

::: hoyo.core.models.ResponseMeta

::: hoyo.core.models.PlayerInfo

::: hoyo.core.models.VerificationResult

::: hoyo.core.models.Issue

::: hoyo.core.models.IconSources
