"""Fetch only public featured characters. No cookies or .env are consulted."""

import asyncio
import os

from hoyo import Hoyo


async def main() -> None:
    async with Hoyo.EnkaHSR(lang="ja") as client:
        result = await client.fetch_showcase(os.environ["HOYO_TARGET_UID"])
        for character in result.characters:
            print(character.name, character.level, len(character.stats))


if __name__ == "__main__":
    asyncio.run(main())
