# Quickstart

Install the distribution from PyPI after its first release:

```sh
pip install hoyo-py
```

Until publication, use the [contributor setup](../development/fixtures.md).
The examples below use [HSR](../games/hsr/index.md), the first supported game;
each game's documentation owns its client names, models and region rules.

Set `HOYO_LTOKEN_V2`, `HOYO_LTUID_V2` and `HSR_GAME_UID` in your environment or
local `.env`. The UID is a game UID; `ltuid_v2` is a HoYoLAB account ID. They are
different identifiers. All example UIDs here are synthetic.

```python
import asyncio
from hoyo import Hoyo, Language


async def main() -> None:
    async with Hoyo.HSR(lang=Language.ENGLISH) as client:
        info = await client.fetch_info("800000002")
        print(info.player.nickname, info.player.level)
        if info.moc.data is not None:
            print(info.moc.data.best_floor, info.moc.data.stars)
        for entry in (await client.fetch_endgames()).upcoming:
            print(entry.name, entry.time.starts_at)


asyncio.run(main())
```

General calendar methods use the general account's UID. Public record methods
require a target UID. An owner call additionally requires an explicit cookie
pair, even when the general account is the owner:

```python
from hoyo import Credentials, HSRClient


async def inspect_owner(client: HSRClient, owner: Credentials) -> None:
    result = await client.fetch_notes("800000001", private_cookies=owner)
    print(result.stamina, result.stamina_recovery.total_seconds())
    profile = await client.fetch_profile("800000001", private_cookies=owner)
    print(profile.player.nickname, [(entry.id, entry.name) for entry in profile.characters])
    if profile.characters:
        build = await client.fetch_character(
            "800000001", profile.characters[0].id, private_cookies=owner
        )
        print(build.character.stats)
```

Enka has a separate client and does not resolve HoYoLAB configuration:

```python
from hoyo import Hoyo


async def inspect_public_showcase() -> None:
    async with Hoyo.EnkaHSR(lang="fr") as client:
        profile = await client.fetch_profile("800000002")
        print(profile.player.nickname)
        if profile.characters:
            result = await client.fetch_character("800000002", profile.characters[0].id)
            print(result.model_dump_json(indent=2))
```

Run `examples/public_records.py`, `examples/owner_builds.py`, or
`examples/enka_showcase.py` after setting the documented environment variables.
The SDK owns its default HTTP session; the async context manager closes it.
Use `fetch_characters(uid)` for all detailed builds. The default response cache
is shared across client contexts; see [caching](../reference/caching.md).
