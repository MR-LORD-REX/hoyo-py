"""Deliberate read-only live validation; output contains only counts and safe statuses."""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from hoyo import AssetStore, Credentials, Hoyo
from hoyo.errors import HoyoError


def report(operation: str, **values: Any) -> None:
    print(json.dumps({"operation": operation, **values}), flush=True)


async def smoke(arguments: argparse.Namespace) -> None:
    cookies = {
        item["name"]: item["value"]
        for item in json.loads(arguments.cookies.read_text(encoding="utf-8"))
        if item["name"] in {"ltoken_v2", "ltuid_v2"}
    }
    owner = Credentials(**cookies, game_uid=arguments.owner_uid)
    assets = AssetStore(arguments.asset_dir)
    async with Hoyo.HSR(owner, env_file=None, asset_store=assets) as client:
        notes = await client.fetch_notes(arguments.owner_uid, private_cookies=owner)
        report("notes", status="ok", expeditions=len(notes.expeditions))
        owned = await client.fetch_showcase(arguments.owner_uid, private_cookies=owner)
        report("owner_builds", status="ok", characters=len(owned.characters))
        restored = type(owned).model_validate_json(owned.model_dump_json())
        assert restored == owned
        progress = await client.fetch_exploration(arguments.owner_uid, private_cookies=owner)
        report("exploration", status="ok", worlds=len(progress.worlds))
        achievements = await client.fetch_achievements(arguments.owner_uid, private_cookies=owner)
        report("achievements", status="ok", categories=len(achievements.categories))
        calendar = await client.fetch_calendar()
        report(
            "calendar", status="ok", events=len(calendar.events), endgames=len(calendar.endgames)
        )
        profile = await client.fetch_profile(arguments.public_uid)
        report(
            "profile",
            status="ok",
            sections={
                name: getattr(profile, name).status
                for name in ("moc", "pure_fiction", "shadow", "anomaly", "currency_wars")
            },
        )
    async with Hoyo.EnkaHSR(asset_store=assets) as client:
        update = await client.update_assets(force=True)
        report("asset_update", status="ok", files=update.files, version=update.version)
        showcase = await client.fetch_showcase(arguments.public_uid)
        report("enka_builds", status="ok", characters=len(showcase.characters))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--owner-uid", required=True)
    parser.add_argument("--public-uid", required=True)
    parser.add_argument("--cookies", type=Path, default=Path("cookies.json"))
    parser.add_argument("--asset-dir", type=Path, default=Path(".hoyo_cache/hsr"))
    try:
        asyncio.run(smoke(parser.parse_args()))
    except HoyoError as error:
        report(
            "failure",
            type=type(error).__name__,
            endpoint=getattr(error, "endpoint", None),
            retcode=getattr(error, "retcode", None),
        )
        raise SystemExit(1) from None


if __name__ == "__main__":
    main()
