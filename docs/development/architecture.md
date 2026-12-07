# Architecture

`src/hoyo/core` owns credentials/configuration, language handling, transport,
cache, safe errors and common models. `providers/hoyolab` owns request signing,
the international record base URL and retcode handling. `games/hsr` owns game
regions/enums, clients, response models, parsers and metadata snapshots.
`_vendor/enka_hsr` holds only the reviewed local model/calculation subset.

The clients share transport behavior but not authentication. HoYoLAB creates an
immutable per-call target identity; private data cannot inherit default cookies.
Enka owns no HoYoLAB credentials. Parsers are deterministic functions over raw
JSON plus explicit metadata. Owner builds remain independent of Enka availability.

The next game should add its own models/parsers/provider routing while reusing
the core. There are intentionally no empty clients or a speculative plugin
system. The public facade is small and model imports stay game-specific.

Asset snapshots contain eleven tables, content checksums and source SHAs.
Provider data is fetched at runtime; the wheel does not ship private fixtures
or the large metadata cache. HoYoLAB observed icon alternatives stay in memory.
