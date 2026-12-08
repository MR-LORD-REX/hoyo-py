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
        verified = await client.verify_cookies(arguments.owner_uid, private_cookies=owner)
        assert verified.success and verified.player is not None
        report("verify_cookies", status="ok", player_available=True)
        owned = await client.fetch_characters(arguments.owner_uid, private_cookies=owner)
        report("owner_builds", status="ok", characters=len(owned.characters))
        restored = type(owned).model_validate_json(owned.model_dump_json())
        assert restored == owned
        if owned.characters:
            single = await client.fetch_character(
                arguments.owner_uid, owned.characters[0].id, private_cookies=owner
            )
            assert single.character == owned.characters[0]
            report("owner_character", status="ok", character_available=True)
        progress = await client.fetch_exploration(arguments.owner_uid, private_cookies=owner)
        report("exploration", status="ok", worlds=len(progress.worlds))
        achievements = await client.fetch_achievements(arguments.owner_uid, private_cookies=owner)
        report("achievements", status="ok", categories=len(achievements.categories))
        calendar = await client.fetch_calendar()
        report(
            "calendar", status="ok", events=len(calendar.events), endgames=len(calendar.endgames)
        )
        info = await client.fetch_info(arguments.public_uid)
        report(
            "info",
            status="ok",
            sections={
                name: getattr(info, name).status
                for name in ("moc", "pure_fiction", "shadow", "anomaly", "currency_wars")
            },
        )
    async with Hoyo.EnkaHSR(asset_store=assets) as client:
        update = await client.update_assets(force=True)
        report("asset_update", status="ok", files=update.files, version=update.version)
        showcase = await client.fetch_characters(arguments.public_uid)
        report("enka_builds", status="ok", characters=len(showcase.characters))
        profile = await client.fetch_profile(arguments.public_uid)
        assert len(profile.characters) == len(showcase.characters)
        verified_uid = await client.verify_uid(arguments.public_uid)
        assert verified_uid.success and verified_uid.player == showcase.player
        report("enka_profile_and_verify", status="ok", characters=len(profile.characters))
        if profile.characters:
            single_public = await client.fetch_character(
                arguments.public_uid, profile.characters[0].id
            )
            assert single_public.character == showcase.characters[0]
            report("enka_character", status="ok", character_available=True)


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
