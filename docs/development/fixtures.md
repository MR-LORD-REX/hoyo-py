# Fixtures and tests

Run `python -m pytest`. Tests block external `aiohttp` requests and use either
sanitized fixture JSON or loopback HTTP servers. No real cookies are required.
`test.py` in the original workspace is a legacy network script, intentionally
excluded by the `tests/` discovery configuration.

Recorded HSR fixtures cover owner/public responses, current/previous clear
periods, all 13 owner-response languages, observed localized name maps and raw
Enka builds. `manifest.json` records capture provenance. Account IDs, UIDs,
nicknames, signatures and cosmetic owner information are sanitized before
writing. Fixture UIDs are synthetic and must not be used for live expectations.

`assets.json` is a reduced offline metadata subset for the recorded Enka roster.
`expected_enka_stats.json` records the independently run enka-py 2.8.0 baseline;
tests compare the locally copied calculator against it for every fixture build.
Its fixture provenance identifies the pinned baseline, not a runtime dependency.

To deliberately recapture, run `python scripts/capture_fixtures.py --owner-uid
YOUR_OWNER_UID --public-uid YOUR_PUBLIC_TARGET` after reviewing the local
`cookies.json` input. Pass `--cookies` to use another path. It performs
read-only owner/public calls, sanitizes before writes and emits only status/count
summaries. Review the resulting files before committing them. Never add `.env`,
`cookies.json`, `uids.txt`, raw inventories or legacy personal output to Git.
`scripts/build_asset_fixture.py` trims an existing local Enka metadata directory.

Coverage includes credential precedence/isolation, owner access enforcement,
regions, locale units, JSON round trips, parser precision, partial profile states,
typed retcodes/errors, retries/timeouts, cancellation/deduplication, cache copies,
stateless sessions and atomic asset updates. CI also checks strict typing,
format/lint, the documentation build and package builds on Python 3.11?3.13.

`scripts/smoke_live.py --owner-uid YOUR_OWNER_UID --public-uid YOUR_PUBLIC_TARGET`
deliberately exercises the real read-only clients using local `cookies.json`.
It prints only counts/statuses, parses all owner builds, refreshes all asset
tables and checks an independent Enka showcase. This is separate from offline
CI and should not be run without valid local credentials.
