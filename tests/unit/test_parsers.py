import copy

import pytest

from hoyo import AssetPolicy, Hoyo, Language, StatType
from hoyo.errors import MissingAssetError, RecordUnavailableError
from hoyo.games.hsr.models.characters import EnkaCharacters
from hoyo.games.hsr.parsers.characters import numeric, parse_enka_characters, parse_owner_characters


@pytest.mark.parametrize("language", list(Language))
def test_native_localized_showcase_fixtures(load_fixture, language):
    raw = load_fixture("localized_" + language.value)["data"]
    original = copy.deepcopy(raw)
    result = parse_owner_characters(raw, "800000001", language)
    assert result.meta.language == language
    assert result.characters[0].name == raw["avatar_list"][0]["name"]
    assert result.characters[0].ascension == 6
    assert result.characters[0].max_level == 80
    assert result.characters[0].ascension_inferred
    assert raw == original
    restored = type(result).model_validate_json(result.model_dump_json())
    assert restored.characters[0].stats == result.characters[0].stats


def test_native_units_relic_slots_and_roll_precision(load_fixture):
    raw = load_fixture("owner_avatar_info")["data"]
    character = parse_owner_characters(raw, "800000001", Language.ENGLISH).characters[0]
    source = next(
        item for item in raw["avatar_list"][0]["properties"] if item["property_type"] == 5
    )
    assert character.stats[StatType.CRIT_RATE].value == pytest.approx(numeric(source["final"]))
    assert {int(relic.type) for relic in character.relics} == {1, 2, 3, 4, 5, 6}
    assert all(not relic.sub_affix_list for relic in character.relics)
    assert all(relic.main_affix_id is None for relic in character.relics)
    assert all(relic.icon_sources.hoyolab for relic in character.relics)
    assert character.light_cone.ascension == 6
    assert character.light_cone.ascension_inferred
    assert not character.light_cone.stats_available
    assert any(
        stat.type == StatType.CRIT_RATE_BASE for relic in character.relics for stat in relic.stats
    )
    assert all(
        stat.type != StatType.CRIT_RATE for relic in character.relics for stat in relic.stats
    )


def test_native_character_icon_helpers_use_roster_ids(load_fixture):
    raw = load_fixture("owner_avatar_info")["data"]
    result = parse_owner_characters(raw, "800000001", Language.ENGLISH)
    for character in result.characters:
        assert character.icon.character_id == character.id
        assert character.icon.round.endswith(f"/{character.id}.png")
        assert character.icon.gacha.endswith(f"/{character.id}.png")
        assert character.icon.card.endswith(f"/{character.id}.png")


@pytest.mark.parametrize(
    "level,ascension,max_level,ambiguous",
    [
        (1, 0, 20, False),
        (20, 0, 20, True),
        (21, 1, 30, False),
        (30, 1, 30, True),
        (31, 2, 40, False),
        (40, 2, 40, True),
        (41, 3, 50, False),
        (50, 3, 50, True),
        (51, 4, 60, False),
        (60, 4, 60, True),
        (61, 5, 70, False),
        (70, 5, 70, True),
        (71, 6, 80, False),
        (80, 6, 80, False),
    ],
)
def test_native_ascension_uses_crossed_level_caps(
    load_fixture, level, ascension, max_level, ambiguous
):
    raw = load_fixture("owner_avatar_info")["data"]
    raw["avatar_list"] = raw["avatar_list"][:1]
    raw["avatar_list"][0]["level"] = level
    raw["avatar_list"][0]["equip"]["level"] = level
    original = copy.deepcopy(raw)
    character = parse_owner_characters(raw, "800000001", Language.ENGLISH).characters[0]
    for item in (character, character.light_cone):
        assert item.ascension == ascension
        assert item.ascension_inferred
        assert item.max_level == max_level
    assert ("ascension" in character.missing_fields) is ambiguous
    assert ("light_cone.ascension" in character.missing_fields) is ambiguous
    assert raw == original


@pytest.mark.parametrize("level", [0, 81, True, 20.5])
@pytest.mark.parametrize("target", ["character", "light_cone"])
def test_native_ascension_rejects_unsupported_levels(load_fixture, level, target):
    from hoyo.errors import ResponseValidationError

    raw = load_fixture("owner_avatar_info")["data"]
    entry = raw["avatar_list"][0]
    if target == "light_cone":
        entry = entry["equip"]
    entry["level"] = level
    with pytest.raises(ResponseValidationError) as error:
        parse_owner_characters(raw, "800000001", Language.ENGLISH)
    assert error.value.endpoint == "avatar/info"


def test_public_characters_are_not_promoted_to_complete_private_builds(load_fixture):
    with pytest.raises(RecordUnavailableError):
        parse_owner_characters(
            load_fixture("public_avatar_info")["data"], "800000002", Language.ENGLISH
        )


@pytest.mark.parametrize(
    "display,expected",
    [
        ("6.4%", 0.064),
        ("6,4%", 0.064),
        ("1\u202f234", 1234),
        ("1.234,5", 1234.5),
        ("1,234.5", 1234.5),
        ("-3.4%", -0.034),
    ],
)
def test_numeric_display_units(display, expected):
    assert numeric(display) == pytest.approx(expected)


def test_unknown_property_requires_explicit_best_effort(load_fixture):
    data = load_fixture("owner_avatar_info")["data"]
    data["property_info"]["999"] = {"name": "New property", "icon": ""}
    data["avatar_list"][0]["properties"].append({"property_type": 999, "final": "10%"})
    with pytest.raises(MissingAssetError):
        parse_owner_characters(data, "800000001", Language.ENGLISH)
    result = parse_owner_characters(data, "800000001", Language.ENGLISH, AssetPolicy.BEST_EFFORT)
    assert result.characters[0].stats["hoyolab:999"].value == 0.1
    assert result.characters[0].issues and result.meta.issues


def test_matching_icon_variants_share_only_observed_native_urls(load_fixture, asset_store):
    native = parse_owner_characters(
        load_fixture("owner_avatar_info")["data"],
        "800000001",
        Language.ENGLISH,
        assets=asset_store,
    )
    public = parse_enka_characters(load_fixture("enka_showcase"), Language.ENGLISH, asset_store)
    native_by_id = {
        relic.id: relic for character in native.characters for relic in character.relics
    }
    shared = [
        relic
        for character in public.characters
        for relic in character.relics
        if relic.id in native_by_id
    ]
    assert shared
    for relic in shared:
        assert relic.icon_sources.hoyolab == native_by_id[relic.id].icon
        assert relic.icon_sources.enka == relic.icon
        assert relic.icon_sources.preferred_url == relic.icon
    assert all("round" not in character.icons for character in native.characters)
    assert all("portrait" not in character.icons for character in public.characters)


def test_absent_optional_icon_metadata_does_not_break_native_parsing(load_fixture):
    from hoyo import AssetStore

    store = AssetStore()
    result = parse_owner_characters(
        load_fixture("owner_avatar_info")["data"], "800000001", Language.ENGLISH, assets=store
    )
    assert result.characters[0].relics[0].icon_sources.hoyolab
    assert result.characters[0].relics[0].icon_sources.enka is None


def test_enka_stats_match_pinned_upstream_baseline(load_fixture, asset_store):
    raw = load_fixture("enka_showcase")
    original = copy.deepcopy(raw)
    result = parse_enka_characters(raw, Language.ENGLISH, asset_store)
    expected = load_fixture("expected_enka_stats")["stats"]
    for character in result.characters:
        assert not character.ascension_inferred
        if character.light_cone is not None:
            assert not character.light_cone.ascension_inferred
        assert {str(key): stat.value for key, stat in character.stats.items()} == pytest.approx(
            expected[str(character.id)]
        )
    assert raw == original
    assert len(EnkaCharacters.model_validate_json(result.model_dump_json()).characters) == 8


@pytest.mark.parametrize("language", list(Language))
def test_enka_multilingual_snapshot(load_fixture, asset_store, language):
    result = parse_enka_characters(load_fixture("enka_showcase"), language, asset_store)
    assert result.characters[0].name
    assert len(result.characters[0].stats) == 19


def test_required_missing_metadata_raises_or_marks_partial(load_fixture, asset_store):
    raw = load_fixture("enka_showcase")
    identifier = str(raw["detailInfo"]["avatarDetailList"][0]["avatarId"])
    del asset_store.table("characters")[identifier]
    with pytest.raises(MissingAssetError):
        parse_enka_characters(raw, Language.ENGLISH, asset_store)
    partial = parse_enka_characters(raw, Language.ENGLISH, asset_store, AssetPolicy.BEST_EFFORT)
    assert partial.characters[0].issues and partial.meta.issues


async def test_enka_never_resolves_hoyolab_credentials(load_fixture, asset_store, monkeypatch):
    from unittest.mock import AsyncMock

    def fail(*args, **kwargs):
        raise AssertionError("Enka attempted credential resolution")

    monkeypatch.setattr("hoyo.core.config.dotenv_values", fail)
    async with Hoyo.EnkaHSR(asset_store=asset_store) as client:
        client._http.get_json = AsyncMock(return_value=load_fixture("enka_showcase"))
        result = await client.fetch_characters("800000002")
        assert result.meta.provider == "enka" and result.characters
        assert "cookies" not in client._http.get_json.call_args.kwargs
