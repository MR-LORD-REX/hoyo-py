"""Character artwork purposes shared by the native and Enka adapters."""

from __future__ import annotations

from typing import Literal

from ....core.models import IconSources
from ..models.character import CharacterIcon


def build_character_images(
    character_id: int,
    provider: Literal["hoyolab", "enka"],
    *,
    hoyolab_avatar: str | None = None,
    hoyolab_portrait: str | None = None,
    hoyolab_card: str | None = None,
) -> dict[str, IconSources]:
    """Pair artwork by purpose without downloading or transforming any bitmap.

    Native ``icon``, ``image`` and ``figure_path`` map to round, gacha and card.
    The aliases describe artwork use, not equal dimensions or circular pixels.
    Native URLs are retained unchanged; empty native fields use an alternative.

    ``IconSources.enka`` identifies an Enka-adapter-derived alternative here.
    The legacy CharacterIcon.card URL is hosted by Yatta, and its host is kept.
    The avatar and portrait keys remain compatibility aliases.
    """
    fallback = CharacterIcon(character_id=character_id)
    images = {
        "round": IconSources(hoyolab=hoyolab_avatar or None, enka=fallback.round, prefer=provider),
        "gacha": IconSources(
            hoyolab=hoyolab_portrait or None, enka=fallback.gacha, prefer=provider
        ),
        "card": IconSources(hoyolab=hoyolab_card or None, enka=fallback.card, prefer=provider),
    }
    images["avatar"] = images["round"]
    images["portrait"] = images["gacha"]
    return images
