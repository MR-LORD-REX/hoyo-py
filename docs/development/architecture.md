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

The public facade is small and model imports stay game-specific. New games
add their own clients, parsers and provider routing while reusing the core;
unsupported games do not receive placeholder clients or API documentation.

HSR asset snapshots contain eleven tables, content checksums and source SHAs.
Provider data is fetched at runtime; the wheel does not ship private fixtures
or the large metadata cache. HoYoLAB observed icon alternatives stay in memory.

## Adding a game

1. Add game-specific clients, enums, models and parsers under
   `src/hoyo/games/<game>/`. Keep credentials, transport and errors in the core.
2. Add a matching `docs/games/<game>/` section. Its overview describes supported
   providers and access rules; `api/` documents public methods/enums and
   `models/` documents their return types. Region and asset guides stay inside
   that game's section.
3. Generate API/model references from the game's source modules with
   mkdocstrings. Link each fetch method to its return-model family and document
   units, precision, missing data and provider differences there.
4. Add the game to the supported-games page and one game group in `mkdocs.yml`.
   Preserve existing game URLs when expanding the navigation.
5. Reuse `docs/guides/` for common usage and `docs/reference/` for common types.
   Move only genuinely shared contracts into those sections; game-specific
   region mappings, stats and metadata tables must not be presented as global.
6. Add the game's sanitized fixtures and offline tests, then run the strict docs
   build. Do not publish an unsupported game's section merely to reserve a slot.

This layout gives each game a stable URL prefix and an independent place to
grow without duplicating authentication or shared response-model documentation.
