"""Application-level owner credential loading; the SDK never supplies this fallback."""

import asyncio
import os

from hoyo import Credentials, Hoyo


async def main() -> None:
    owner = Credentials(
        ltoken_v2=os.environ["HOYO_OWNER_LTOKEN_V2"],
        ltuid_v2=os.environ["HOYO_OWNER_LTUID_V2"],
        game_uid=os.environ["HOYO_OWNER_GAME_UID"],
    )
    async with Hoyo.HSR() as client:
        uid = os.environ["HOYO_OWNER_GAME_UID"]
        profile = await client.fetch_profile(uid, private_cookies=owner)
        print([(entry.id, entry.name) for entry in profile.characters])
        if profile.characters:
            result = await client.fetch_character(
                uid, profile.characters[0].id, private_cookies=owner
            )
            print(result.model_dump_json(indent=2))


if __name__ == "__main__":
    asyncio.run(main())
