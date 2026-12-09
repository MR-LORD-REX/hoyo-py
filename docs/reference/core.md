# Shared configuration

Credentials, language and asset policy are importable directly from `hoyo`.
Exception types are in `hoyo.errors`; shared response metadata lives under
`hoyo.core.models`. Game clients, enums and return models are documented
under their own [game reference](../games/index.md).

Caching is enabled across client contexts by default. See
[response caching](caching.md) for custom cache objects and fresh-response checks.

::: hoyo.core.auth.Credentials

::: hoyo.core.locale.Language

::: hoyo.core.models.AssetPolicy

::: hoyo.core.observability.HttpEvent
