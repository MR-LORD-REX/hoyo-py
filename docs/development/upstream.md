# Upstream and releases

hoyo-py uses GPL-3.0-only. The HSR models and calculation subset were adapted
from enka-py 2.8.0. Source hashes, attribution and local modifications accompany
the distribution, together with the original GPL license text. No installed
`enka` import is required. API data and artwork remain third-party material;
the library does not distribute game artwork in its wheel.

When updating copied code, review aliases, slot meanings, stat units,
enhancement mechanics and calculation changes. Regenerate an independent
baseline only after understanding a changed result. Preserve attribution and
run the offline tests, language checks and JSON round-trip checks before release.
Each future game's copied assets or code need their own provenance review.

Before tagging a release, run the [validation commands](fixtures.md#validation),
inspect the wheel/source archive for intended package and license files, and
perform a deliberate live smoke run with valid credentials when needed. Keep
private output out of CI. HTTP 200 does not establish API success, and a missing
record must not be interpreted as a zero clear.

For production consumers, review the [HSR support matrix](../games/hsr/support.md)
and [production deployment guide](../guides/production.md) before upgrading.
Confirm endpoint coverage, region restrictions, cache/freshness assumptions,
asset revisions and the documented retry/error behavior. Keep a rollback target
for the last known-good package and asset snapshot.

The PyPI distribution name is `hoyo-py`; the Python import remains `hoyo`.
The release workflow uses PyPI Trusted Publishing. Its publisher configuration
must match repository `MR-LORD-REX/hoyo-py`, workflow `release.yml` and GitHub
environment `pypi`. The publish job requests only the OIDC token permission and
does not use a long-lived PyPI API token. It publishes the built artifact with
PyPI attestations enabled. GitHub environment reviewer rules are managed in the
repository settings; the current `pypi` environment has no required reviewer.

The current beta release is `0.1.0b1`; the tagged release workflow publishes it
to PyPI and backward compatibility is not yet promised. Broader roster/region
coverage and ongoing upstream monitoring remain part of production
qualification.

Until a stable release policy is published, treat model fields, aliases,
provider routing and undocumented upstream values as changeable. Pin versions
in applications and use the changelog to review breaking changes rather than
assuming semantic-versioning guarantees.

The package declares Python 3.11 or newer; CI currently validates Python 3.11,
3.12 and 3.13. Runtime dependency ranges are `aiohttp` 3.x, `pydantic` 2.x,
`python-dotenv` 1.x and `platformdirs` 4.x, within the lower bounds in
`pyproject.toml`. These ranges describe installation compatibility, not a
promise that every version combination has been independently exercised.
