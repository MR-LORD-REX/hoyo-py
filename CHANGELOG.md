# Changelog

Release changes are listed here and linked from each GitHub release.

## Unreleased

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
