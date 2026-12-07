"""Subset user-supplied Enka metadata for an offline, account-free parser fixture."""

import argparse
import json
from pathlib import Path
from typing import Any


def build(source: Path, fixture: Path, output: Path) -> None:
    raw = json.loads(fixture.read_text(encoding="utf-8"))
    tables = {
        path.stem: json.loads(path.read_text(encoding="utf-8")) for path in source.glob("*.json")
    }
    characters = raw["detailInfo"]["avatarDetailList"]
    identifiers = {str(character["avatarId"]) for character in characters}
    equipment = {
        str(character["equipment"]["tid"]) for character in characters if character.get("equipment")
    }
    relics = {
        str(relic["tid"]) for character in characters for relic in character.get("relicList", [])
    }
    traces = {
        str(trace["pointId"]) for character in characters for trace in character["skillTreeList"]
    }
    filtered: dict[str, Any] = {}
    for name, allowed in (
        ("characters", identifiers),
        ("light_cone", equipment),
        ("relic", relics),
    ):
        filtered[name] = {key: value for key, value in tables[name].items() if key in allowed}
    sets = {str(value["SetID"]) for value in filtered["relic"].values()}
    ranks = {
        str(identifier)
        for value in filtered["characters"].values()
        for identifier in value["RankIDList"]
    }
    for name, allowed in (
        ("skill", traces),
        ("skill_tree", traces),
        ("eidolons", ranks),
        ("relic_set", sets),
    ):
        filtered[name] = {key: value for key, value in tables[name].items() if key in allowed}
    avatar = str(raw["detailInfo"]["headIcon"])
    filtered["avatars"] = {avatar: tables["avatars"][avatar]}
    filtered["property_config"] = tables["property_config"]
    metadata = tables["promotions"]
    filtered["promotions"] = {}
    for name, allowed in (
        ("avatar", identifiers),
        ("equipment", equipment),
        ("equipmentSkill", equipment),
        ("tree", traces),
    ):
        filtered["promotions"][name] = {
            key: value for key, value in metadata[name].items() if key in allowed
        }
    filtered["promotions"]["relic"] = {
        "setSkill": {
            key: value for key, value in metadata["relic"]["setSkill"].items() if key in sets
        }
    }
    keys = set(filtered["property_config"])

    def collect(value: Any) -> None:
        if isinstance(value, dict):
            for item in value.values():
                collect(item)
        elif isinstance(value, list):
            for item in value:
                collect(item)
        elif isinstance(value, (str, int)):
            keys.add(str(value))

    collect(filtered)
    filtered["text_map"] = {
        language: {key: value for key, value in entries.items() if key in keys}
        for language, entries in tables["text_map"].items()
    }
    package = {
        "version": "fixture-enka-2.8.0",
        "tables": filtered,
        "provenance": "Subset of supplied Enka metadata; see UPSTREAM.md",
    }
    output.write_text(json.dumps(package, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {output}: {output.stat().st_size} bytes")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", type=Path, default=Path(".enka_py/assets/hsr"))
    parser.add_argument(
        "--showcase", type=Path, default=Path("tests/fixtures/hsr/enka_showcase.json")
    )
    parser.add_argument("--output", type=Path, default=Path("tests/fixtures/hsr/assets.json"))
    arguments = parser.parse_args()
    build(arguments.assets, arguments.showcase, arguments.output)
