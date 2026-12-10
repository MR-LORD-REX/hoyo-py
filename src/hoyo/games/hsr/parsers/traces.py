"""Preserve native effective trace levels and resolve unambiguous stage text."""

from __future__ import annotations

from typing import Any

from ....core.errors import MissingAssetError
from ....core.models import IconSources
from ..assets.store import AssetStore
from ..enums import TraceType
from ..models.character import Trace


def _trained_cap(assets: AssetStore | None, identifier: int) -> int | None:
    if assets is None:
        return None
    try:
        metadata = assets.lookup("skill_tree", identifier)
    except MissingAssetError:
        return None
    if not isinstance(metadata, dict):
        return None
    maximum = metadata.get("maxLevel")
    if isinstance(maximum, int) and not isinstance(maximum, bool) and maximum > 0:
        return maximum
    return None


def _stage_text(trace: Trace) -> tuple[str, str]:
    candidates: set[tuple[str, str]] = set()
    for stage in trace.skill_stages:
        if str(stage.get("level")) != str(trace.level):
            continue
        name, description = stage.get("name", ""), stage.get("desc", "")
        if isinstance(name, str) and isinstance(description, str):
            candidates.add((name, description))
    if len(candidates) == 1:
        return next(iter(candidates))
    return "", ""


def parse_native_trace(raw: dict[str, Any], assets: AssetStore | None = None) -> Trace:
    """Parse one HoYoLAB skill-tree point without applying another rank bonus.

    Native ``level`` and ``is_rank_work`` describe the effective skill already.
    An applied bonus does not disclose its amount, so the trained level and
    bonus remain unknown. An explicitly unboosted point has a zero bonus.
    Optional tree metadata supplies the trained cap, never an effective cap.
    Multiple same-level variants remain in ``skill_stages``; top-level text is
    filled only when all matching stages agree on their name and description.
    """
    identifier = int(raw["point_id"])
    point_type = int(raw.get("point_type", 0))
    rank_work = raw.get("is_rank_work")
    level = int(raw["level"])
    icon = raw.get("item_url") or ""
    trace = Trace.model_validate(
        {
            "id": identifier,
            "level": level,
            "trained_level": level if rank_work is False else None,
            "eidolon_bonus": 0 if rank_work is False else None,
            "boosted": rank_work if isinstance(rank_work, bool) else False,
            "is_rank_work": rank_work,
            "type": TraceType(point_type)
            if point_type in TraceType._value2member_map_
            else TraceType.UNKNOWN,
            "raw_point_type": point_type,
            "icon": icon,
            "icon_sources": IconSources(hoyolab=icon or None),
            "anchor": raw.get("anchor", ""),
            "is_activated": raw.get("is_activated"),
            "skill_stages": raw.get("skill_stages") or [],
            "pre_point": raw.get("pre_point"),
            "remake": raw.get("remake") or "",
            "special_point_type": raw.get("special_point_type") or "",
            "type_description": raw.get("remake") or "",
            "max_level": _trained_cap(assets, identifier),
        }
    )
    trace.name, trace.description = _stage_text(trace)
    return trace
