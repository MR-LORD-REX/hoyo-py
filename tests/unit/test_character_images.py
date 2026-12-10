"""Canonical image purposes retain source URLs and legacy aliases."""

from __future__ import annotations

from urllib.parse import urlsplit

import pytest

from hoyo.games.hsr.models.character import CharacterIcon
from hoyo.games.hsr.parsers.images import build_character_images

NATIVE_AVATAR = (
    "https://act-webstatic.hoyoverse.com/darkmatter/hkrpg/prod_gf_cn/"
    "item_icon_ubd4re/45fe4333169df99705ab6cd332d7e174.png"
)
NATIVE_PORTRAIT = (
    "https://act-webstatic.hoyoverse.com/game_record/hkrpg/custom/avatar_image/1510@2x.png"
)
NATIVE_CARD = (
    "https://act-webstatic.hoyoverse.com/darkmatter/hkrpg/prod_gf_cn/"
    "item_icon_ubd4re/f64be67efd07df09830d047538db7e47.png"
)


@pytest.mark.parametrize("provider", ["hoyolab", "enka"])
def test_observed_urls_and_source_preference_survive_aliasing(provider):
    images = build_character_images(
        1510,
        provider,
        hoyolab_avatar=NATIVE_AVATAR,
        hoyolab_portrait=NATIVE_PORTRAIT,
        hoyolab_card=NATIVE_CARD,
    )
    fallback = CharacterIcon(character_id=1510)
    for key, native, alternative in [
        ("round", NATIVE_AVATAR, fallback.round),
        ("gacha", NATIVE_PORTRAIT, fallback.gacha),
        ("card", NATIVE_CARD, fallback.card),
    ]:
        source = images[key]
        assert source.hoyolab == native
        assert source.enka == alternative
        assert source.prefer == provider
        assert source.preferred_url == (native if provider == "hoyolab" else alternative)
    assert images["avatar"] is images["round"]
    assert images["portrait"] is images["gacha"]
    assert set(images) == {"round", "gacha", "card", "avatar", "portrait"}


@pytest.mark.parametrize("provider", ["hoyolab", "enka"])
@pytest.mark.parametrize("empty_value", [None, ""])
def test_missing_native_art_uses_existing_public_alternatives(provider, empty_value):
    images = build_character_images(
        1308,
        provider,
        hoyolab_avatar=empty_value,
        hoyolab_portrait=empty_value,
        hoyolab_card=empty_value,
    )
    fallback = CharacterIcon(character_id=1308)
    assert images["round"].preferred_url == fallback.round
    assert images["gacha"].preferred_url == fallback.gacha
    assert images["card"].preferred_url == fallback.card
    assert all(source.hoyolab is None for source in images.values())


def test_partial_native_art_does_not_invent_a_hashed_card_url():
    images = build_character_images(
        1510, "hoyolab", hoyolab_avatar=NATIVE_AVATAR, hoyolab_portrait=NATIVE_PORTRAIT
    )
    assert images["round"].preferred_url == NATIVE_AVATAR
    assert images["gacha"].preferred_url == NATIVE_PORTRAIT
    assert images["card"].hoyolab is None
    assert images["card"].preferred_url == CharacterIcon(character_id=1510).card


def test_hosts_and_source_canvas_urls_are_preserved():
    images = build_character_images(
        1510,
        "hoyolab",
        hoyolab_avatar=NATIVE_AVATAR,
        hoyolab_portrait=NATIVE_PORTRAIT,
        hoyolab_card=NATIVE_CARD,
    )
    assert urlsplit(images["round"].enka).hostname == "enka.network"
    assert urlsplit(images["gacha"].enka).hostname == "enka.network"
    assert urlsplit(images["card"].enka).hostname == "sr.yatta.moe"
    assert "@2x.png" in images["gacha"].hoyolab
    assert images["card"].hoyolab == NATIVE_CARD
    assert images["round"].model_dump()["hoyolab"] == NATIVE_AVATAR
