# Upstream and releases

This project uses GPL-3.0-only. `UPSTREAM.md` in the source checkout records the
enka-py 2.8.0 source subset, SHA-256 baselines and local modifications. Its
original license text is retained under `licenses/`. No installed `enka` import
is required. API data and game artwork remain third-party material; the SDK
does not distribute artwork in its wheel.

When updating the copied code, review model aliases, slot meanings, stat units,
enhancement mechanics and calculation changes. Regenerate an independent
baseline only after understanding a changed result. Keep the source attribution
and run the offline tests and language/round-trip checks before release.

Before tagging a version, run the commands in the README, inspect built wheel
contents for only intended package/license files, and perform a separately
authorized live smoke run with local credentials. Do not place credentials or
private output in CI. Check upstream behavior rather than assuming an HTTP 200
means success or that a missing endpoint means a zero clear.

The initial version is `0.1.0a1`. Backward compatibility is not yet promised.
Long-term production qualification needs broader roster/region observations and
ongoing service monitoring; fixture success alone does not establish that.
