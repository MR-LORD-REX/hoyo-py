"""Resolve item/set metadata and group equipped pieces without altering stats."""

from __future__ import annotations

from collections import defaultdict
from typing import Any

from ....core.errors import MissingAssetError
from ....core.locale import Language
from ....core.models import AssetPolicy, Issue
from ..assets.store import AssetStore
from ..models.character import Character, EquippedRelicSet, Relic


def _missing(assets: AssetStore | None, table: str, identifier: str | int) -> MissingAssetError:
    return MissingAssetError(table, str(identifier), assets.version if assets else "unloaded")


def _entry(assets: AssetStore | None, table: str, identifier: str | int) -> dict[str, Any]:
    if assets is None:
        raise _missing(assets, table, identifier)
    entry = assets.lookup(table, identifier)
    if not isinstance(entry, dict):
        raise _missing(assets, table, identifier)
    return entry


def _report(
    character: Character, policy: AssetPolicy, error: MissingAssetError, *paths: str
) -> None:
    if policy == AssetPolicy.STRICT:
        raise error
    for path in paths:
        if path not in character.missing_fields:
            character.missing_fields.append(path)
    issue = Issue(
        code="missing_assets",
        message=str(error),
        endpoint="avatar/info" if character.provider == "hoyolab" else "showcase",
    )
    if issue not in character.issues:
        character.issues.append(issue)


def _set_id(entry: dict[str, Any]) -> int:
    value = entry.get("SetID")
    if isinstance(value, bool) or not isinstance(value, (int, str)):
        raise ValueError("Invalid set identifier")
    identifier = int(value)
    if identifier <= 0:
        raise ValueError("Invalid set identifier")
    return identifier


def _name(
    assets: AssetStore | None, row: dict[str, Any], identifier: int, language: Language
) -> str:
    text = _entry(assets, "text_map", language.value)
    value = text.get(str(row.get("name")))
    if not isinstance(value, str) or not value:
        raise _missing(assets, "relic_set.name", identifier)
    return value


def _icon(assets: AssetStore | None, row: dict[str, Any], identifier: int) -> str:
    value = row.get("icon")
    if not isinstance(value, str) or not value:
        raise _missing(assets, "relic_set.icon", identifier)
    if value.startswith(("https://", "http://")):
        return value
    return "https://enka.network/ui/hsr/" + value.removeprefix("/ui/hsr/").lstrip("/")


def resolve_native_relic_sets(
    character: Character,
    assets: AssetStore | None,
    language: Language,
    policy: AssetPolicy = AssetPolicy.STRICT,
) -> None:
    """Fill each native relic's set identity/name using its item ID only."""
    for relic in character.relics:
        path = f"relics.{relic.id}"
        try:
            entry = _entry(assets, "relic", relic.id)
            identifier = _set_id(entry)
        except (MissingAssetError, ValueError):
            relic.set_id = None
            relic.set_name = None
            _report(
                character,
                policy,
                _missing(assets, "relic", relic.id),
                path + ".set_id",
                path + ".set_name",
            )
            continue
        relic.set_id = identifier
        try:
            row = _entry(assets, "relic_set", identifier)
            relic.set_name = _name(assets, row, identifier, language)
        except MissingAssetError as error:
            relic.set_name = None
            _report(character, policy, error, path + ".set_name")


def build_equipped_relic_sets(
    character: Character,
    assets: AssetStore | None,
    language: Language,
    policy: AssetPolicy = AssetPolicy.STRICT,
) -> list[EquippedRelicSet]:
    """Group resolved IDs into two/four-piece tiers shared by both providers.

    Unknown IDs and single pieces are omitted. Three pieces activate the two-piece
    tier; planar sets always use that tier. Names/icons can be unavailable under
    BEST_EFFORT while a known identifier and active tier remain useful.
    """
    grouped: dict[int, list[Relic]] = defaultdict(list)
    for relic in character.relics:
        if relic.set_id is not None and relic.set_id > 0:
            grouped[relic.set_id].append(relic)
    result: list[EquippedRelicSet] = []
    for identifier, relics in sorted(grouped.items()):
        if len(relics) < 2:
            continue
        path = f"equipped_relic_sets.{identifier}"
        name = next((relic.set_name for relic in relics if relic.set_name), None)
        icon = None
        row = None
        try:
            row = _entry(assets, "relic_set", identifier)
        except MissingAssetError as error:
            paths = [path + ".icon"]
            if name is None:
                paths.append(path + ".name")
            _report(character, policy, error, *paths)
        else:
            try:
                name = _name(assets, row, identifier, language)
            except MissingAssetError as error:
                _report(character, policy, error, path + ".name")
            try:
                icon = _icon(assets, row, identifier)
            except MissingAssetError as error:
                _report(character, policy, error, path + ".icon")
        planar = all(int(relic.type) in {5, 6} for relic in relics)
        if row is not None and isinstance(row.get("is_planar"), bool):
            planar = row["is_planar"]
        result.append(
            EquippedRelicSet(
                set_id=identifier,
                name=name,
                icon=icon,
                relic_count=2 if planar or len(relics) < 4 else 4,
            )
        )
    character.equipped_relic_sets = result
    return result
