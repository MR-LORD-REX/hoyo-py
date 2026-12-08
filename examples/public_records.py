"""Run after configuring the general account and HOYO_TARGET_UID."""

import asyncio
import os

from hoyo import Hoyo, Schedule


async def main() -> None:
    async with Hoyo.HSR() as client:
        info = await client.fetch_info(os.environ["HOYO_TARGET_UID"])
        if info.moc.data is not None:
            print(info.moc.data.stars)
        previous = await client.fetch_pf(os.environ["HOYO_TARGET_UID"], schedule=Schedule.PREVIOUS)
        print(previous.best_floor)


if __name__ == "__main__":
    asyncio.run(main())
