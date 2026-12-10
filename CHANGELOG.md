# Changelog

Release changes are listed here and linked from each GitHub release.

## 0.1.0b2 - 2026-12-10

Beta release normalizing HoYoLAB and Enka character builds, preserving native
precision and effective trace levels, and separating equipped cavern/planar sets.

### Fixed

- Enka enhancement IDs, exact/enhanced-scoped eidolon skill matching and
  cumulative bonuses, with trained levels retained across repeat enrichment.
- Stat formatting preserves native percentages and numeric observations while
  applying shared two-place SPD display and Enka's single percentage truncation.
- Canonical planar slot labels and additional-eidolon icon provenance.
- Native relic substat aliases now match Enka's canonical types without merging
  flat and percentage HP/ATK/DEF contributions.
- HoYoLAB effective trace levels are preserved without a second rank boost;
  unambiguous native stage names/descriptions and trained caps are exposed.
- Unreported assist flags and empty native servant placeholders remain `None`.
- Equipped cavern/planar set summaries omit unavailable upstream set artwork
  instead of serializing broken icon URLs.
- Round-avatar URLs use the official `AvatarRoundIcon/Avatar/` directory,
  including Pearl and Aeon Aha.

### Added

- Precise Enka HP/ATK/DEF/SPD base and added stat components.
- Validated recovery of missing Enka relic properties from complete affix
  metadata, with derived provenance and explicit incomplete-data handling.
- Shared equipped set IDs, localized names and two/four-piece threshold
  projections for HoYoLAB and Enka.
- Separate `equipped_planar_sets` summaries for matching planar sphere/rope
  pairs; `equipped_relic_sets` now contains only cavern set groups.
- Reported substat roll counts, runtime upgrade counts and native recommended/
  custom preference lists with explicit unknown totals.
- Native additional eidolons in the shared `affinitive_eidolons` list, retaining
  the existing raw extra-eidolon field.
- Runtime ordered display stats and own-element damage bonus access, plus
  common character image-purpose aliases with provider provenance preserved.

### Changed

- Core HSR asset updates use modern official Enka files with schema adapters;
  supplemental skill/text/icon data and existing cache compatibility remain.
- New snapshots record normalization version and source paths alongside
  revision pins and checksums.
- Detailed native builds load metadata for equipped relics as well as cones and
  promotion boundaries. Localized character/cone/stat labels use validated
  metadata with native fallback and retained overridden labels in `native_name`.
- Native SPD padding is display-only; hidden relic precision remains unknown.
- Equipped-set summaries contain `set_id`, `name` and `relic_count`; their removed
  `icon` input is also discarded when loading earlier JSON exports.

### Notes

- Cumulative E3/E5 Elation bonuses follow the separate rank definitions and
  intentionally differ from the captured website's overwrite behavior.
- Stable semantic skill roles and removal of existing provider fields remain
  deferred. Current raw/category/stage metadata and legacy aliases are retained.
- Missing Enka trace artwork for character 1511 remains an upstream issue; the
  library preserves the supplied trace URLs.

## 0.1.0b1 - 2026-12-09

Beta release focused on production readiness and documentation.

### Added

- Configurable HTTP/provider observability hooks for cache events, retries,
  validation failures, request outcomes and provider availability.
- HSR asset preloading through `load_assets()` with snapshot reuse and stale
  in-memory fallback when refreshes fail.
- Compatibility documentation covering supported regions, Python versions and
  dependency ranges.
- PyPI Trusted Publishing with an isolated `pypi` GitHub environment and
  artifact attestations.

### Changed

- Updated the package version from `0.1.0a2` to `0.1.0b1` and classified the
  project as Beta.
- Documented `Notes.period_score` as the weekly Currency Wars/Divergent
  Universe score and `PlayerStats.max_simulated_universe_world` as the highest
  unlocked Simulated Universe world.
- Expanded production deployment, asset lifecycle and release documentation.

### Notes

- Provider compatibility, model fields and undocumented upstream values may
  still change before a stable release.

## 0.1.0a2 - 2026-12-08

First alpha release of `hoyo-py`.

### Added

- Typed asynchronous HoYoLAB and Enka HSR clients.
- Public information, profiles, character rosters and detailed character builds.
- Private HoYoLAB owner methods with explicit cookie handling.
- Enka public showcase methods, UID verification and compact character selection.
- Shared response caching, lazy HSR metadata assets and multilingual name maps.
- Calendar, schedule, endgame, progress and profile models.
- GitHub Pages documentation and tagged PyPI release automation.

### Notes

- HoYoLAB native character totals and omitted stats remain provider-sourced.
- Character and light-cone promotion phases are inferred from level boundaries and
  confirmed from native base HP, ATK and DEF when the metadata match is unique.
- The release is an alpha; APIs and models may change before a stable release.
