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
        showcase = await client.fetch_showcase(
            os.environ["HOYO_OWNER_GAME_UID"], private_cookies=owner
        )
        print(showcase.model_dump_json(indent=2))


if __name__ == "__main__":
    asyncio.run(main())
