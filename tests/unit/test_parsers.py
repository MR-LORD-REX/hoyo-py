import copy

import pytest

from hoyo import AssetPolicy, Hoyo, Language, StatType
from hoyo.errors import MissingAssetError, RecordUnavailableError
from hoyo.games.hsr.models.characters import EnkaCharacters
from hoyo.games.hsr.parsers.characters import numeric, parse_enka_characters, parse_owner_characters


@pytest.mark.parametrize("language", list(Language))
def test_native_localized_showcase_fixtures(load_fixture, asset_store, language):
    raw = load_fixture("localized_" + language.value)["data"]
    original = copy.deepcopy(raw)
    result = parse_owner_characters(raw, "800000001", language, assets=asset_store)
    assert result.meta.language == language
    assert result.characters[0].name == raw["avatar_list"][0]["name"]
    assert result.characters[0].ascension == 6
    assert result.characters[0].max_level == 80
    assert result.characters[0].ascension_inferred
    cone = result.characters[0].light_cone
    assert cone.stats_available
    for stat, identifier in zip(cone.stats, (26, 28, 30), strict=True):
        assert stat.name == asset_store.lookup("text_map", language.value)[str(stat.type)]
        native_name = raw["property_info"][str(identifier)]["name"]
        assert stat.native_name == (native_name if native_name != stat.name else None)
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
    assert any(
        stat.type == StatType.CRIT_RATE for relic in character.relics for stat in relic.sub_stats
    )
    assert all(
        stat.type != StatType.CRIT_RATE_BASE
        for relic in character.relics
        for stat in relic.sub_stats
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
    "level,expected",
    [
        (1, (52.8, 21.6, 24.0)),
        (21, (274.56, 112.32, 124.8)),
        (80, (1164.24, 476.28, 529.2)),
    ],
)
def test_native_cone_promotion_stats_preserve_precision_and_labels(
    load_fixture, asset_store, level, expected
):
    raw = load_fixture("owner_avatar_info")["data"]
    raw["avatar_list"] = raw["avatar_list"][:1]
    raw["avatar_list"][0]["equip"]["level"] = level
    original = copy.deepcopy(raw)
    character = parse_owner_characters(
        raw, "800000001", Language.ENGLISH, assets=asset_store
    ).characters[0]
    cone = character.light_cone
    assert cone.stats_available
    assert [stat.type for stat in cone.stats] == [
        StatType.BASE_HP,
        StatType.BASE_ATK,
        StatType.BASE_DEF,
    ]
    assert [stat.value for stat in cone.stats] == pytest.approx(expected)
    assert "light_cone.stats" not in character.missing_fields
    for stat, identifier in zip(cone.stats, (26, 28, 30), strict=True):
        assert stat.name == raw["property_info"][str(identifier)]["name"]
        assert stat.icon_sources.hoyolab == raw["property_info"][str(identifier)]["icon"]
        assert stat.raw_value is None and not stat.is_percentage
    assert (
        character.stats[StatType.MAX_HP].raw_value
        == raw["avatar_list"][0]["properties"][0]["final"]
    )
    assert raw == original
    restored = type(character).model_validate_json(character.model_dump_json())
    assert restored.light_cone.stats == cone.stats


def test_native_cone_stats_match_all_equipped_enka_fixture_cones(load_fixture, asset_store):
    raw = load_fixture("owner_avatar_info")["data"]
    raw["avatar_list"] = raw["avatar_list"][:1]
    expected = parse_enka_characters(load_fixture("enka_showcase"), Language.ENGLISH, asset_store)
    compared = 0
    for character in expected.characters:
        cone = character.light_cone
        if cone is None:
            continue
        raw["avatar_list"][0]["equip"].update(
            id=cone.id, level=cone.level, rank=cone.superimpose, name=cone.name, rarity=cone.rarity
        )
        result = parse_owner_characters(raw, "800000001", Language.ENGLISH, assets=asset_store)
        calculated = result.characters[0].light_cone
        assert calculated.stats_available
        assert {str(stat.type): stat.value for stat in calculated.stats} == pytest.approx(
            {str(stat.type): stat.value for stat in cone.stats}
        )
        compared += 1
    assert compared == 8


def test_native_cone_base_stats_ignore_superimposition_and_path_mismatch(load_fixture, asset_store):
    raw = load_fixture("owner_avatar_info")["data"]
    raw["avatar_list"] = raw["avatar_list"][:1]
    entry = raw["avatar_list"][0]
    entry["base_type"] = 7
    entry["equip"]["rank"] = 1
    first = parse_owner_characters(raw, "800000001", Language.ENGLISH, assets=asset_store)
    entry["equip"]["rank"] = 5
    second = parse_owner_characters(raw, "800000001", Language.ENGLISH, assets=asset_store)
    assert first.characters[0].light_cone.path != first.characters[0].path
    assert first.characters[0].light_cone.stats == second.characters[0].light_cone.stats


@pytest.mark.parametrize("level", [20, 30, 40, 50, 60, 70])
def test_native_boundary_cone_stats_remain_explicitly_unavailable(load_fixture, asset_store, level):
    raw = load_fixture("owner_avatar_info")["data"]
    raw["avatar_list"] = raw["avatar_list"][:1]
    raw["avatar_list"][0]["equip"]["level"] = level
    character = parse_owner_characters(
        raw, "800000001", Language.ENGLISH, assets=asset_store
    ).characters[0]
    assert character.light_cone.stats == []
    assert not character.light_cone.stats_available
    assert {"light_cone.stats", "light_cone.ascension"} <= set(character.missing_fields)


def test_native_cone_missing_promotion_is_strict_or_explicitly_partial(load_fixture, asset_store):
    raw = load_fixture("owner_avatar_info")["data"]
    raw["avatar_list"] = raw["avatar_list"][:1]
    del asset_store.lookup("promotions", "equipment")["23057"]["6"]
    with pytest.raises(MissingAssetError) as error:
        parse_owner_characters(raw, "800000001", Language.ENGLISH, assets=asset_store)
    assert error.value.table == "promotions.equipment"
    assert error.value.identifier == "23057:6"
    result = parse_owner_characters(
        raw, "800000001", Language.ENGLISH, AssetPolicy.BEST_EFFORT, assets=asset_store
    )
    character = result.characters[0]
    assert not character.light_cone.stats_available and character.light_cone.stats == []
    assert "light_cone.stats" in character.missing_fields
    assert character.issues[0].code == "missing_assets"
    assert result.meta.issues == character.issues


@pytest.mark.parametrize("invalid_value", [None, True, "invalid", -1, float("inf"), float("nan")])
def test_native_cone_invalid_promotion_never_returns_partial_stat_blocks(
    load_fixture, asset_store, invalid_value
):
    raw = load_fixture("owner_avatar_info")["data"]
    raw["avatar_list"] = raw["avatar_list"][:1]
    asset_store.lookup("promotions", "equipment")["23057"]["6"]["BaseDefence"] = invalid_value
    with pytest.raises(MissingAssetError):
        parse_owner_characters(raw, "800000001", Language.ENGLISH, assets=asset_store)
    result = parse_owner_characters(
        raw, "800000001", Language.ENGLISH, AssetPolicy.BEST_EFFORT, assets=asset_store
    )
    assert result.characters[0].light_cone.stats == []
    assert not result.characters[0].light_cone.stats_available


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
    assert all(
        {"round", "gacha", "card"} <= character.icons.keys() for character in native.characters
    )
    assert all(
        {"round", "gacha", "card"} <= character.icons.keys() for character in public.characters
    )
    for character in native.characters:
        assert character.icons["round"] == character.icons["avatar"]
        assert character.icons["gacha"] == character.icons["portrait"]


def test_absent_optional_icon_metadata_does_not_break_native_parsing(load_fixture, asset_store):
    from hoyo import AssetStore

    store = AssetStore.from_tables(
        {name: asset_store.table(name) for name in ("promotions", "relic", "relic_set", "text_map")}
    )
    result = parse_owner_characters(
        load_fixture("owner_avatar_info")["data"], "800000001", Language.ENGLISH, assets=store
    )
    assert result.characters[0].relics[0].icon_sources.hoyolab
    assert all(stat.icon_sources.enka is None for stat in result.characters[0].stats.values())
    assert result.characters[0].light_cone.stats_available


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
