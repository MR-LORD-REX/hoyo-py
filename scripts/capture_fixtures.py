"""Capture read-only official responses, replacing account identity before writing."""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import aiohttp

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from hoyo.core.locale import Language
from hoyo.providers.hoyolab.signing import record_headers

BASE = "https://sg-act-public-api.hoyolab.com/event/game_record/hkrpg/api/"


def sanitize(value: Any, replacements: dict[str, str], key: str = "") -> Any:
    if key in {"nickname", "signature", "role_name", "player_name"}:
        return "Fixture Player"
    if key in {"cur_head_icon_url", "phone_background_image_url", "head_icon_frame_url"}:
        return ""
    if isinstance(value, dict):
        return {name: sanitize(item, replacements, name) for name, item in value.items()}
    if isinstance(value, list):
        return [sanitize(item, replacements, key) for item in value]
    if isinstance(value, int) and str(value) in replacements:
        return int(replacements[str(value)])
    if isinstance(value, str):
        for original, substitute in replacements.items():
            value = value.replace(original, substitute)
        return value
    return value


async def capture(cookie_file: Path, owner_uid: str, public_uid: str, output: Path) -> None:
    cookies = {
        item["name"]: item["value"]
        for item in json.loads(cookie_file.read_text(encoding="utf-8"))
        if item["name"] in {"ltoken_v2", "ltuid_v2"}
    }
    replacements = {
        owner_uid: "800000001",
        public_uid: "800000002",
        cookies["ltuid_v2"]: "100000001",
    }
    output.mkdir(parents=True, exist_ok=True)
    semaphore = asyncio.Semaphore(2)
    manifest: dict[str, Any] = {
        "captured_at": datetime.now(UTC).isoformat(),
        "source": BASE,
        "synthetic_account_identifiers": True,
        "files": {},
    }
    async with aiohttp.ClientSession(
        cookie_jar=aiohttp.DummyCookieJar(), timeout=aiohttp.ClientTimeout(total=40)
    ) as session:

        async def fetch(
            name: str, endpoint: str, uid: str, language: Language = Language.ENGLISH, **extra: str
        ) -> dict[str, Any]:
            params = {"role_id": uid, "server": "prod_official_asia", **extra}
            async with semaphore:
                async with session.get(
                    BASE + endpoint,
                    params=params,
                    cookies=cookies,
                    headers=record_headers(language),
                ) as response:
                    response.raise_for_status()
                    data: dict[str, Any] = await response.json()
            clean = sanitize(data, replacements)
            if endpoint == "avatar/info" and clean.get("data", {}).get("avatar_list"):
                clean["data"]["avatar_list"] = clean["data"]["avatar_list"][:3]
            encoded = json.dumps(clean, ensure_ascii=False, indent=2)
            for secret in cookies.values():
                if secret in encoded:
                    raise RuntimeError("Sanitization rejected a credential in the response")
            (output / (name + ".json")).write_text(encoded + "\n", encoding="utf-8")
            manifest["files"][name + ".json"] = {
                "endpoint": endpoint,
                "locale": language.value,
                "retcode": clean.get("retcode"),
            }
            print(f"Captured {name}: retcode={clean.get('retcode')}", flush=True)
            return data

        jobs = []
        for target, uid in (("owner", owner_uid), ("public", public_uid)):
            for endpoint in (
                "index",
                "role/basicInfo",
                "note",
                "achievement_info",
                "chest_info",
                "get_act_calender",
                "grid_fight",
                "challenge_peak",
                "periodic_act",
            ):
                extra = {"schedule_type": "1"} if endpoint == "challenge_peak" else {}
                jobs.append(fetch(f"{target}_{endpoint.replace('/', '_')}", endpoint, uid, **extra))
            jobs.append(fetch(f"{target}_avatar_info", "avatar/info", uid, need_wiki="true"))
            for endpoint in ("challenge", "challenge_story", "challenge_boss"):
                for period in ("1", "2"):
                    jobs.append(
                        fetch(
                            f"{target}_{endpoint}_{period}",
                            endpoint,
                            uid,
                            schedule_type=period,
                            need_all="true",
                        )
                    )
        await asyncio.gather(*jobs)
        locale_dir = output / "locales"
        locale_dir.mkdir(exist_ok=True)
        for language in Language:
            data = await fetch(
                "localized_" + language.value, "avatar/info", owner_uid, language, need_wiki="true"
            )
            payload = data.get("data")
            if data.get("retcode") != 0 or not isinstance(payload, dict):
                raise RuntimeError(f"Locale capture failed: {language.value}")
            names: dict[str, Any] = {
                "language": language.value,
                "coverage": "observed_owner_roster",
                "characters": {},
                "light_cones": {},
                "relics": {},
                "properties": payload.get("property_info", {}),
            }
            for character in payload.get("avatar_list", []):
                names["characters"][str(character["id"])] = character["name"]
                if equipment := character.get("equip"):
                    names["light_cones"][str(equipment["id"])] = equipment["name"]
                for relic in character.get("relics", []) + character.get("ornaments", []):
                    names["relics"][str(relic["id"])] = relic["name"]
            (locale_dir / (language.value + ".json")).write_text(
                json.dumps(names, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
            )
        url = f"https://enka.network/api/hsr/uid/{public_uid}"
        async with session.get(
            url, headers={"User-Agent": "hoyo-py fixture research/0.1"}
        ) as response:
            response.raise_for_status()
            enka = sanitize(await response.json(), replacements)
            enka.pop("owner", None)
            (output / "enka_showcase.json").write_text(
                json.dumps(enka, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
            )
        (output / "manifest.json").write_text(
            json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
        )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cookies", type=Path, default=Path("cookies.json"))
    parser.add_argument("--owner-uid", required=True)
    parser.add_argument("--public-uid", required=True)
    parser.add_argument("--output", type=Path, default=Path("tests/fixtures/hsr"))
    arguments = parser.parse_args()
    asyncio.run(
        capture(arguments.cookies, arguments.owner_uid, arguments.public_uid, arguments.output)
    )


if __name__ == "__main__":
    main()
