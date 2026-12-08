# Changelog

Release changes are listed here and linked from each GitHub release.

## Unreleased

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
