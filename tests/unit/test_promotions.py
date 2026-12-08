import copy

import pytest

from hoyo import AssetPolicy, Language, StatType
from hoyo.errors import MissingAssetError
from hoyo.games.hsr.parsers.characters import parse_owner_characters


def _set_bases(entry, values):
    properties = {item["property_type"]: item for item in entry["properties"]}
    for identifier, value in zip((1, 2, 3), values, strict=True):
        properties[identifier]["base"] = str(value)


@pytest.fixture
def boundary_data(load_fixture):
    data = load_fixture("owner_avatar_info")["data"]
    data["avatar_list"] = data["avatar_list"][:1]
    entry = data["avatar_list"][0]
    entry["level"] = entry["equip"]["level"] = 60
    _set_bases(entry, (1628, 635, 874))
    return data


@pytest.mark.parametrize("identifier", [1209, 1312, 1105, 1109, 1008, 1002])
def test_observed_native_boundary_phases(load_fixture, asset_store, boundary_data, identifier):
    case = next(
        item for item in load_fixture("promotion_boundaries")["cases"] if item["id"] == identifier
    )
    entry = boundary_data["avatar_list"][0]
    entry.update(id=case["id"], name=case["name"], level=case["level"])
    _set_bases(entry, case["base"])
    if case["equipment"] is None:
        entry["equip"] = None
    else:
        entry["equip"].update(id=case["equipment"]["id"], level=case["equipment"]["level"])
    original = copy.deepcopy(boundary_data)
    character = parse_owner_characters(
        boundary_data, "800000001", Language.ENGLISH, assets=asset_store
    ).characters[0]
    assert character.ascension == case["ascension"]
    assert character.max_level == (70 if case["ascension"] == 5 else 80)
    assert character.ascension_inferred and "ascension" not in character.missing_fields
    if character.light_cone is not None:
        assert character.light_cone.ascension == case["equipment"]["ascension"]
        assert character.light_cone.stats_available
    assert boundary_data == original
    restored = type(character).model_validate_json(character.model_dump_json())
    assert restored.ascension == character.ascension
    assert restored.max_level == character.max_level


@pytest.mark.parametrize(
    "character_phase,cone_phase,bases",
    [
        (4, 4, (1628, 635, 874)),
        (4, 5, (1712, 669, 913)),
        (5, 4, (1685, 656, 910)),
        (5, 5, (1769, 691, 948)),
    ],
)
def test_joint_boundaries_add_bases_before_display_truncation(
    asset_store, boundary_data, character_phase, cone_phase, bases
):
    _set_bases(boundary_data["avatar_list"][0], bases)
    character = parse_owner_characters(
        boundary_data, "800000001", Language.ENGLISH, assets=asset_store
    ).characters[0]
    cone = character.light_cone
    assert character.ascension == character_phase
    assert cone.ascension == cone_phase
    assert character.max_level == (60 if character_phase == 4 else 70)
    assert cone.max_level == (60 if cone_phase == 4 else 70)
    assert not {"ascension", "light_cone.ascension", "light_cone.stats"} & set(
        character.missing_fields
    )
    assert cone.stats_available and len(cone.stats) == 3
    assert cone.ascension_inferred
    assert [stat.value for stat in cone.stats] == pytest.approx(
        (836.88, 342.36, 380.4) if cone_phase == 4 else (921.36, 376.92, 418.8)
    )


@pytest.mark.parametrize("phase,bases", [(0, (1251, 471, 747)), (1, (1314, 497, 776))])
def test_cone_only_boundary_uses_unambiguous_character_phase(
    asset_store, boundary_data, phase, bases
):
    entry = boundary_data["avatar_list"][0]
    entry["level"] = 80
    entry["equip"]["level"] = 20
    _set_bases(entry, bases)
    character = parse_owner_characters(
        boundary_data, "800000001", Language.ENGLISH, assets=asset_store
    ).characters[0]
    assert character.ascension == 6
    assert character.light_cone.ascension == phase
    assert character.light_cone.stats_available
    assert "light_cone.ascension" not in character.missing_fields


def test_boundary_matching_preserves_native_totals_and_localized_bases(asset_store, boundary_data):
    entry = boundary_data["avatar_list"][0]
    _set_bases(entry, ("1\u202f628", 635, 874))
    entry["properties"][0].update(final="9.999,9", add="8.371,9")
    character = parse_owner_characters(
        boundary_data, "800000001", Language.GERMAN, assets=asset_store
    ).characters[0]
    assert character.ascension == character.light_cone.ascension == 4
    assert character.stats[StatType.MAX_HP].value == 9999.9
    assert character.stats[StatType.MAX_HP].raw_value == "9.999,9"
    assert character.stats[StatType.MAX_HP].added_value == 8371.9


@pytest.mark.parametrize("property_id", [1, 2, 3])
def test_boundary_match_requires_each_base_stat(asset_store, boundary_data, property_id):
    entry = boundary_data["avatar_list"][0]
    stat = next(item for item in entry["properties"] if item["property_type"] == property_id)
    stat["base"] = str(int(stat["base"]) + 1)
    character = parse_owner_characters(
        boundary_data, "800000001", Language.ENGLISH, assets=asset_store
    ).characters[0]
    assert {"ascension", "light_cone.ascension", "light_cone.stats"} <= set(
        character.missing_fields
    )
    assert not character.light_cone.stats_available


@pytest.mark.parametrize("property_id", [1, 2, 3])
def test_missing_native_base_cannot_confirm_a_phase(asset_store, boundary_data, property_id):
    entry = boundary_data["avatar_list"][0]
    stat = next(item for item in entry["properties"] if item["property_type"] == property_id)
    del stat["base"]
    character = parse_owner_characters(
        boundary_data, "800000001", Language.ENGLISH, assets=asset_store
    ).characters[0]
    assert {"ascension", "light_cone.ascension"} <= set(character.missing_fields)


@pytest.mark.parametrize("kind,identifier", [("avatar", "1506"), ("equipment", "23057")])
def test_multiple_matching_phases_remain_unresolved(asset_store, boundary_data, kind, identifier):
    rows = asset_store.lookup("promotions", kind)[identifier]
    rows["5"] = copy.deepcopy(rows["4"])
    character = parse_owner_characters(
        boundary_data, "800000001", Language.ENGLISH, assets=asset_store
    ).characters[0]
    assert character.ascension == character.light_cone.ascension == 4
    assert {"ascension", "light_cone.ascension", "light_cone.stats"} <= set(
        character.missing_fields
    )
    assert character.light_cone.stats == []


@pytest.mark.parametrize("kind,identifier", [("avatar", "1506"), ("equipment", "23057")])
def test_missing_candidate_metadata_cannot_create_a_unique_match(
    asset_store, boundary_data, kind, identifier
):
    del asset_store.lookup("promotions", kind)[identifier]["5"]
    with pytest.raises(MissingAssetError) as error:
        parse_owner_characters(boundary_data, "800000001", Language.ENGLISH, assets=asset_store)
    assert error.value.table == f"promotions.{kind}"
    assert error.value.identifier == f"{identifier}:5"
    result = parse_owner_characters(
        boundary_data, "800000001", Language.ENGLISH, AssetPolicy.BEST_EFFORT, assets=asset_store
    )
    character = result.characters[0]
    assert {"ascension", "light_cone.ascension"} <= set(character.missing_fields)
    assert not character.light_cone.stats_available
    assert character.issues[0].code == "missing_assets"
    assert result.meta.issues == character.issues


@pytest.mark.parametrize("invalid", [None, True, "invalid", -1, float("inf"), float("nan")])
def test_invalid_character_promotion_cannot_confirm_a_phase(asset_store, boundary_data, invalid):
    asset_store.lookup("promotions", "avatar")["1506"]["5"]["HPBase"] = invalid
    with pytest.raises(MissingAssetError):
        parse_owner_characters(boundary_data, "800000001", Language.ENGLISH, assets=asset_store)
    character = parse_owner_characters(
        boundary_data, "800000001", Language.ENGLISH, AssetPolicy.BEST_EFFORT, assets=asset_store
    ).characters[0]
    assert "ascension" in character.missing_fields
    assert character.issues[0].code == "missing_assets"


def test_missing_character_metadata_preserves_known_cone_stats(asset_store, boundary_data):
    entry = boundary_data["avatar_list"][0]
    entry["equip"]["level"] = 1
    _set_bases(entry, (844, 314, 518))
    del asset_store.lookup("promotions", "avatar")["1506"]["5"]
    character = parse_owner_characters(
        boundary_data, "800000001", Language.ENGLISH, AssetPolicy.BEST_EFFORT, assets=asset_store
    ).characters[0]
    assert "ascension" in character.missing_fields
    assert "light_cone.ascension" not in character.missing_fields
    assert character.light_cone.ascension == 0
    assert character.light_cone.stats_available
