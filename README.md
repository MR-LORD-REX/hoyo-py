# hoyo-async

An async, typed, data-only Python SDK for HoYoLAB and Enka. Honkai: Star Rail is
the first supported game. Python 3.11+; GPL-3.0-only.

**Status: initial alpha.** The transport, parsers, fixtures and documentation are
implemented; this is not a claim of long-term production validation. HoYoLAB's
record endpoints are undocumented and may change without notice.

## Install from this checkout

```sh
python -m pip install -e ".[dev,docs]"
```

The distribution is `hoyo-async`; the import is `hoyo`. There is no runtime
dependency on `enka`, Playwright, a card renderer or a browser.

## Public records through HoYoLAB

Configure `HOYO_LTOKEN_V2`, `HOYO_LTUID_V2` and `HOYO_GAME_UID` in the process
environment or a local `.env` (see `.env.example`). `HOYO_GAME_UID` belongs to
the general cookie account. Public methods take a separate target UID.

```python
import asyncio
from hoyo import Hoyo, Language, Schedule


async def main() -> None:
    async with Hoyo.HSR(lang=Language.ENGLISH) as client:
        record = await client.fetch_moc("800000002", schedule=Schedule.CURRENT)
        print(record.stars)
        calendar = await client.fetch_endgames()
        print([entry.name for entry in calendar.upcoming])


asyncio.run(main())
```

The UIDs in examples and fixtures are synthetic placeholders. Replace them.

## Private owner builds

Every owner method requires **explicit per-call owner cookies**, even when the
client's general credentials happen to belong to that owner:

```python
from hoyo import Credentials, HSRClient, StatType


async def owner_builds(client: HSRClient, owner: Credentials) -> None:
    showcase = await client.fetch_showcase("800000001", private_cookies=owner)
    for character in showcase.characters:
        print(character.name, character.stats[StatType.CRIT_RATE].formatted_value)
```

Pass a `Credentials` object or mapping containing `ltoken_v2`, `ltuid_v2` and,
optionally, matching `game_uid`. `fetch_notes`, `fetch_showcase`,
`fetch_achievements` and `fetch_exploration` never fall back to general cookies.

## Public showcases through Enka

```python
from hoyo import Hoyo


async def public_builds() -> None:
    async with Hoyo.EnkaHSR(lang="ja") as client:
        showcase = await client.fetch_showcase("800000002")
        print([character.name for character in showcase.characters])
```

Enka never reads HoYoLAB credentials. Its first fetch acquires versioned metadata
if no cached snapshot exists. Refresh explicitly with `await client.update_assets()`.
Owner HoYoLAB builds parse their native names/stats without that download.

## Scope

- Shared character, light-cone, relic, stat, trace and eidolon models.
- Thirteen languages, typed notes/progress, banners/events/endgame schedules.
- MoC, Pure Fiction, Apocalyptic Shadow, Anomaly and Currency Wars records;
  a concise profile with explicit partial-section states.
- Credential-scoped caching, cancellation-aware request deduplication, bounded
  retries, typed exceptions and opt-in redacted debug logging.
- Native image sources and verified metadata alternatives. Different artwork
  variants stay separate; unobserved HoYoLAB URLs remain absent.

Endgame **schedules** exclude events. Endgame **records** are period-specific,
not a lifetime-best history. HK/TW is unsupported. Region names follow
`hsr_cards`; explicit region aliases are accepted without claiming every alias
has been tested against a live regional service.

## Develop and document

```sh
python -m pytest
python -m ruff check .
python -m ruff format --check .
python -m mypy
python -m mkdocs build --strict
python -m build
```

Tests use sanitized recorded JSON and local HTTP servers, with external network
blocked. See `docs/development/fixtures.md` before recapturing private fixtures.
`python -m mkdocs serve` previews the multi-folder documentation. The Pages
workflow deploys it after GitHub Pages is configured to use GitHub Actions.

See `plan.md` for implementation decisions and `UPSTREAM.md` for the pinned
enka-py model/calculation provenance. Original GPL license text is in `licenses/`.
