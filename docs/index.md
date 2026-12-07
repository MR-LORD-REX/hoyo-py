# hoyo-async

Typed async data access for Honkai: Star Rail. `Hoyo.HSR` uses HoYoLAB cookies;
`Hoyo.EnkaHSR` fetches public showcases independently. Both return the same
character-build types. This initial alpha targets Python 3.11+ under GPL-3.0-only.

Start with [Quickstart](guides/quickstart.md), then choose a client under
**Public methods** and inspect its model family under **Return models**.

The supported scope is international HoYoLAB battle records, owner notes and
progress, owner builds, calendar schedules, and Enka featured builds. There is
no rendering, login automation or automatic cookie refresh. Endgame schedules
and endgame clear records have separate APIs.

The implementation was checked against sanitized observations captured on
December 7, 2026. Endpoint access, asset coverage and upstream schemas can change.
See [Fixtures and tests](development/fixtures.md) for the reproducible baseline.
