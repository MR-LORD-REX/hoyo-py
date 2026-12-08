"""Fetch only public featured characters. No cookies or .env are consulted."""

import asyncio
import os

from hoyo import Hoyo


async def main() -> None:
    async with Hoyo.EnkaHSR(lang="ja") as client:
        uid = os.environ["HOYO_TARGET_UID"]
        profile = await client.fetch_profile(uid)
        print(profile.player.nickname, [(entry.id, entry.name) for entry in profile.characters])
        if profile.characters:
            result = await client.fetch_character(uid, profile.characters[0].id)
            print(result.model_dump_json(indent=2))


if __name__ == "__main__":
    asyncio.run(main())
