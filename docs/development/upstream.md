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

The PyPI distribution name is `hoyo-py`; the Python import remains `hoyo`.
The first alpha release is `0.1.0a1`; PyPI publication is planned and backward
compatibility is not yet promised. Broader roster/region coverage and ongoing
upstream monitoring remain part of production qualification.
