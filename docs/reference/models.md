# Shared response metadata

Response wrappers contain `ResponseMeta` with provider, requested language,
schema version, normalization timestamp and partial-data issues. `fetched_at`
currently marks model construction time; transport-cache hits can reconstruct
models from older payloads. Use native `observed_at`/`server_time` when available
to determine upstream observation time.

Shared models retain unknown upstream fields in `model_extra`. Fields with
renamed human-friendly attributes accept both their normalized name and the
upstream alias. `model_dump()` uses normalized names unless `by_alias=True` is
requested. Computed properties are serialized and recalculated on read-back.
The frozen Credentials model instead forbids unexpected fields.

::: hoyo.core.models.ResponseMeta

::: hoyo.core.models.PlayerInfo

::: hoyo.core.models.VerificationResult

::: hoyo.core.models.Issue

::: hoyo.core.models.IconSources
