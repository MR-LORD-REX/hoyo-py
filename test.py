import enka
import asyncio

async def test_enka_hsr_client():
    async with enka.HSRClient() as client:
        await client.update_assets()
        data = await client.fetch_showcase(800556377)
        with open("test_enka_hsr_client.json", "w", encoding="utf-8") as f:
            f.write(data.model_dump_json(indent=2))

asyncio.run(test_enka_hsr_client())