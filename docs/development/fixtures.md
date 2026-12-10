# Development and tests

Clone the repository and install contributor dependencies:

```sh
git clone https://github.com/MR-LORD-REX/hoyo-py.git
cd hoyo-py
python -m pip install -e ".[dev,docs]"
```

## Validation

```sh
python -m pytest
python -m ruff check .
python -m ruff format --check .
python -m mypy
python -m mkdocs build --strict
python -m build
```

Tests live under `tests/` and block external `aiohttp` requests. They use
sanitized recorded JSON or loopback HTTP servers; no real cookies are required.
CI checks Python 3.11 through 3.13, strict typing, formatting/lint, the
reference-site build and package builds.

## Game fixtures

Each game owns a `tests/fixtures/<game>/` directory. The HSR fixtures cover
owner/public responses, current/previous clear periods, all thirteen response
languages, observed localized name maps and raw Enka builds. The fixture
manifest records capture provenance. Identifiers, player labels and cosmetic
owner information are sanitized before writing. Fixture UIDs are synthetic.
The record-card fixture uses the observed endpoint schema with synthetic roles
in deliberately misleading game/UID/region order to exercise exact selection.

The HSR asset fixture is a reduced offline metadata subset for the recorded
roster. Its expected-stat fixture records the independently run enka-py 2.8.0
baseline, allowing comparisons against the locally adapted calculator without
a runtime dependency on that package.

`native_relic_metadata.json` adds public item/set records and set-name labels
for native owner/localization captures. Its source revisions and snapshot
checksum are recorded, and the merge preserves the original promotion tables
and Enka golden stat numbers. The selected Pela trace fixture retains observed
effective levels and stage text with replacement public icon URLs. Regression
tests cover native aliasing, display-only SPD padding, set thresholds, reported
roll preferences, missing data, image-purpose provenance and JSON round trips.

To deliberately capture HSR fixtures, supply a cookie export explicitly:

```sh
python scripts/capture_fixtures.py --cookies /path/to/export.json --owner-uid OWNER_UID --public-uid PUBLIC_UID
```

The capture performs read-only calls and sanitizes before writing. Review its
output before committing it. Keep credential exports, environment secrets and
unsanitized responses outside source control. `scripts/build_asset_fixture.py`
trims metadata for deterministic offline tests.

`scripts/smoke_live.py` accepts the same explicit cookie-export and UID arguments
for a deliberate live validation run. It prints counts/statuses and exercises
the real clients separately from offline CI. Never provide private credentials
to public CI jobs.
