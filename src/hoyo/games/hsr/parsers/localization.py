"""Use validated localized metadata labels without inventing translations."""

from __future__ import annotations

from ....core.errors import MissingAssetError
from ....core.locale import Language
from ..assets.store import AssetStore


def localized_label(
    assets: AssetStore | None, language: Language, key: str | int, fallback: str
) -> str:
    if assets is None:
        return fallback
    try:
        text = assets.lookup("text_map", language.value)
        value = text.get(str(key))
    except (MissingAssetError, AttributeError):
        return fallback
    if not isinstance(value, str) or not value or "#" in value or "<" in value:
        return fallback
    return value


def localized_item_name(
    assets: AssetStore | None,
    language: Language,
    table: str,
    identifier: int,
    name_field: str,
    fallback: str,
) -> str:
    if assets is None:
        return fallback
    try:
        key = assets.lookup(table, identifier)[name_field]["Hash"]
    except (MissingAssetError, KeyError, TypeError):
        return fallback
    return localized_label(assets, language, key, fallback)
