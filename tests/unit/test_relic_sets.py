"""Set identity/tier normalization must leave native numeric observations intact."""

import copy

import pytest

from hoyo import AssetPolicy, AssetStore, Language, StatType
from hoyo.errors import MissingAssetError
from hoyo.games.hsr.enums import RelicType
from hoyo.games.hsr.models.character import Character, EquippedRelicSet, Relic, Stat
from hoyo.games.hsr.parsers.relic_sets import build_equipped_relic_sets, resolve_native_relic_sets


def set_case(pieces, *, provider="hoyolab"):
    relics = []
    items = {}
    definitions = {}
    text = {"en": {}, "es": {}}
    for identifier, count in pieces:
        planar = identifier >= 300
        definitions[str(identifier)] = {
            "name": f"set-{identifier}",
            "icon": f"/ui/hsr/SpriteOutput/ItemIcon/{identifier}.png",
            "is_planar": planar,
            "set_nums": [2] if planar else [2, 4],
        }
        text["en"][f"set-{identifier}"] = f"Set {identifier}"
        text["es"][f"set-{identifier}"] = f"Conjunto {identifier}"
        for index in range(count):
            item_id = 60000 + len(relics)
            items[str(item_id)] = {"SetID": identifier}
            relics.append(
                Relic(
                    id=item_id,
                    level=15,
                    rarity=5,
                    type=5 + index % 2 if planar else 1 + index % 4,
                    name="Native item name",
                    icon="https://example.invalid/native.png",
                    stats=[
                        Stat(type=StatType.HP_DELTA, value=705, raw_value="705", property_id=27),
                        Stat(type=StatType.SPEED_DELTA, value=9, raw_value="9", property_id=51),
                    ],
                    reported_roll_counts=[4],
                    set_id=identifier if provider == "enka" else None,
                    set_name=f"Set {identifier}" if provider == "enka" else None,
                )
            )
    character = Character(
        id=1506,
        level=80,
        traces=[],
        relics=relics,
        provider=provider,
        stats={StatType.SPD: Stat(type=StatType.SPD, value=204, raw_value="204")},
    )
    assets = AssetStore.from_tables({"relic": items, "relic_set": definitions, "text_map": text})
    return character, assets


@pytest.mark.parametrize("count,tier", [(1, None), (2, 2), (3, 2), (4, 4), (5, 4)])
def test_equipped_piece_tiers_preserve_native_values(count, tier):
    character, assets = set_case([(101, count)])
    before = [
        (relic.stats, relic.reported_roll_counts, relic.name, relic.icon)
        for relic in character.relics
    ]
    original = copy.deepcopy(before)
    final_stats = copy.deepcopy(character.stats)
    resolve_native_relic_sets(character, assets, Language.ENGLISH)
    build_equipped_relic_sets(character, assets, Language.ENGLISH)
    assert all(relic.set_id == 101 and relic.set_name == "Set 101" for relic in character.relics)
    if tier is None:
        assert character.equipped_relic_sets == []
    else:
        group = character.equipped_relic_sets[0]
        assert (group.set_id, group.name, group.relic_count) == (101, "Set 101", tier)
        assert set(group.model_dump()) == {"set_id", "name", "relic_count"}
    assert [
        (relic.stats, relic.reported_roll_counts, relic.name, relic.icon)
        for relic in character.relics
    ] == original
    assert character.stats == final_stats
    assert character.equipped_planar_sets == []
    assert all(
        relic.main_affix_id is None and relic.sub_affix_list == [] for relic in character.relics
    )
    assert all(not relic.stats_derived for relic in character.relics)
    assert not character.issues and not character.missing_fields


@pytest.mark.parametrize("count,active", [(1, False), (2, True), (3, True), (4, True)])
def test_planar_group_requires_a_sphere_and_rope_and_caps_at_two(count, active):
    character, assets = set_case([(301, count)])
    resolve_native_relic_sets(character, assets, Language.ENGLISH)
    build_equipped_relic_sets(character, assets, Language.ENGLISH)
    assert character.equipped_relic_sets == []
    if active:
        assert len(character.equipped_planar_sets) == 1
        assert character.equipped_planar_sets[0].relic_count == 2
    else:
        assert character.equipped_planar_sets == []


@pytest.mark.parametrize("provider", ["hoyolab", "enka"])
def test_distinct_two_piece_sets_stay_separate_and_enka_needs_no_item_lookup(provider):
    character, assets = set_case([(102, 2), (101, 2), (301, 2)], provider=provider)
    if provider == "hoyolab":
        resolve_native_relic_sets(character, assets, Language.ENGLISH)
    else:
        assets.table("relic").clear()
    returned = build_equipped_relic_sets(character, assets, Language.ENGLISH)
    assert [(group.set_id, group.relic_count) for group in character.equipped_relic_sets] == [
        (101, 2),
        (102, 2),
    ]
    assert [(group.set_id, group.relic_count) for group in character.equipped_planar_sets] == [
        (301, 2)
    ]
    assert returned == character.equipped_relic_sets
    restored = Character.model_validate_json(character.model_dump_json())
    assert restored.equipped_relic_sets == character.equipped_relic_sets
    assert restored.equipped_planar_sets == character.equipped_planar_sets


def test_requested_language_controls_item_and_group_set_names():
    character, assets = set_case([(101, 2)])
    resolve_native_relic_sets(character, assets, Language.SPANISH)
    build_equipped_relic_sets(character, assets, Language.SPANISH)
    assert all(relic.set_name == "Conjunto 101" for relic in character.relics)
    assert character.equipped_relic_sets[0].name == "Conjunto 101"


def test_unknown_item_is_strict_or_explicitly_partial_without_affix_inference():
    character, assets = set_case([(101, 2), (102, 2)])
    unknown = character.relics[0]
    del assets.table("relic")[str(unknown.id)]
    before = copy.deepcopy(unknown.stats)
    with pytest.raises(MissingAssetError) as error:
        resolve_native_relic_sets(character, assets, Language.ENGLISH)
    assert error.value.table == "relic"
    resolve_native_relic_sets(character, assets, Language.ENGLISH, AssetPolicy.BEST_EFFORT)
    build_equipped_relic_sets(character, assets, Language.ENGLISH, AssetPolicy.BEST_EFFORT)
    assert unknown.set_id is None and unknown.set_name is None
    assert unknown.stats == before and not unknown.stats_derived
    assert unknown.main_affix_id is None and unknown.sub_affix_list == []
    assert f"relics.{unknown.id}.set_id" in character.missing_fields
    assert f"relics.{unknown.id}.set_name" in character.missing_fields
    assert character.issues
    assert [(group.set_id, group.relic_count) for group in character.equipped_relic_sets] == [
        (102, 2)
    ]


def test_missing_name_keeps_known_identity_and_group_tier_with_none_name():
    character, assets = set_case([(101, 2)])
    del assets.lookup("text_map", "en")["set-101"]
    with pytest.raises(MissingAssetError):
        resolve_native_relic_sets(character, assets, Language.ENGLISH)
    resolve_native_relic_sets(character, assets, Language.ENGLISH, AssetPolicy.BEST_EFFORT)
    build_equipped_relic_sets(character, assets, Language.ENGLISH, AssetPolicy.BEST_EFFORT)
    assert all(relic.set_id == 101 and relic.set_name is None for relic in character.relics)
    group = character.equipped_relic_sets[0]
    assert group.set_id == 101 and group.name is None and group.relic_count == 2
    assert set(group.model_dump()) == {"set_id", "name", "relic_count"}
    assert "equipped_relic_sets.101.name" in character.missing_fields


@pytest.mark.parametrize("provider", ["hoyolab", "enka"])
@pytest.mark.parametrize("policy", [AssetPolicy.STRICT, AssetPolicy.BEST_EFFORT])
def test_missing_icon_metadata_is_not_an_error_for_either_group_collection(provider, policy):
    character, assets = set_case([(101, 2), (301, 2)], provider=provider)
    del assets.lookup("relic_set", 101)["icon"]
    del assets.lookup("relic_set", 301)["icon"]
    if provider == "hoyolab":
        resolve_native_relic_sets(character, assets, Language.ENGLISH)
    for _ in range(2):
        build_equipped_relic_sets(character, assets, Language.ENGLISH, policy)
    group = character.equipped_relic_sets[0]
    assert (group.set_id, group.name, group.relic_count) == (101, "Set 101", 2)
    planar = character.equipped_planar_sets[0]
    assert (planar.set_id, planar.name, planar.relic_count) == (301, "Set 301", 2)
    assert set(group.model_dump()) == set(planar.model_dump()) == {"set_id", "name", "relic_count"}
    assert not character.issues and not character.missing_fields
    restored = Character.model_validate_json(character.model_dump_json())
    assert restored.equipped_relic_sets == character.equipped_relic_sets
    assert restored.equipped_planar_sets == character.equipped_planar_sets


def test_unloaded_metadata_never_fabricates_native_set_identity():
    character, _ = set_case([(101, 2), (301, 2)])
    with pytest.raises(MissingAssetError):
        resolve_native_relic_sets(character, None, Language.ENGLISH)
    resolve_native_relic_sets(character, None, Language.ENGLISH, AssetPolicy.BEST_EFFORT)
    build_equipped_relic_sets(character, None, Language.ENGLISH, AssetPolicy.BEST_EFFORT)
    assert all(relic.set_id is None and relic.set_name is None for relic in character.relics)
    assert character.equipped_relic_sets == [] and character.equipped_planar_sets == []
    assert character.issues


@pytest.mark.parametrize("provider", ["hoyolab", "enka"])
@pytest.mark.parametrize("policy", [AssetPolicy.STRICT, AssetPolicy.BEST_EFFORT])
def test_known_identity_and_names_need_no_further_group_metadata(provider, policy):
    character, assets = set_case([(101, 2), (301, 2)], provider=provider)
    if provider == "hoyolab":
        resolve_native_relic_sets(character, assets, Language.ENGLISH)
    build_equipped_relic_sets(character, None, Language.ENGLISH, policy)
    group = character.equipped_relic_sets[0]
    assert group.set_id == 101 and group.name == "Set 101" and group.relic_count == 2
    planar = character.equipped_planar_sets[0]
    assert planar.set_id == 301 and planar.name == "Set 301" and planar.relic_count == 2
    assert set(group.model_dump()) == set(planar.model_dump()) == {"set_id", "name", "relic_count"}
    assert not character.issues and not character.missing_fields


def test_captured_native_item_ids_resolve_to_known_localized_sets(load_fixture, asset_store):
    raw = load_fixture("owner_avatar_info")["data"]["avatar_list"][0]
    character = Character(
        id=raw["id"],
        level=raw["level"],
        traces=[],
        provider="hoyolab",
        relics=[
            Relic(id=entry["id"], level=entry["level"], type=int(entry["pos"]))
            for entry in raw["relics"] + raw["ornaments"]
        ],
    )
    resolve_native_relic_sets(character, asset_store, Language.ENGLISH)
    build_equipped_relic_sets(character, asset_store, Language.ENGLISH)
    assert [
        (group.set_id, group.name, group.relic_count) for group in character.equipped_relic_sets
    ] == [
        (129, "Ever-Glorious Magical Girl", 4),
    ]
    assert [
        (group.set_id, group.name, group.relic_count) for group in character.equipped_planar_sets
    ] == [
        (325, "Punklorde Stage Zero", 2),
    ]


@pytest.mark.parametrize("provider", ["hoyolab", "enka"])
def test_different_planar_set_ids_do_not_create_an_active_pair(provider):
    character, assets = set_case([(101, 4), (301, 1), (302, 1)], provider=provider)
    character.relics[-1].type = RelicType.LINK_ROPE
    original_stats = copy.deepcopy(character.stats)
    if provider == "hoyolab":
        resolve_native_relic_sets(character, assets, Language.ENGLISH)
    build_equipped_relic_sets(character, assets, Language.ENGLISH)
    assert [(group.set_id, group.relic_count) for group in character.equipped_relic_sets] == [
        (101, 4)
    ]
    assert character.equipped_planar_sets == []
    assert character.stats == original_stats


@pytest.mark.parametrize("slot", [RelicType.PLANAR_SPHERE, RelicType.LINK_ROPE])
def test_duplicate_same_slot_planar_items_are_not_a_matching_pair(slot):
    character, assets = set_case([(301, 2)])
    for relic in character.relics:
        relic.type = slot
    resolve_native_relic_sets(character, assets, Language.ENGLISH)
    build_equipped_relic_sets(character, assets, Language.ENGLISH)
    assert character.equipped_relic_sets == [] and character.equipped_planar_sets == []


@pytest.mark.parametrize("provider", ["hoyolab", "enka"])
def test_actual_slots_override_conflicting_set_category_metadata(provider):
    character, assets = set_case([(101, 4), (301, 2)], provider=provider)
    assets.lookup("relic_set", 101)["is_planar"] = True
    assets.lookup("relic_set", 301)["is_planar"] = False
    if provider == "hoyolab":
        resolve_native_relic_sets(character, assets, Language.ENGLISH)
    build_equipped_relic_sets(character, assets, Language.ENGLISH)
    assert [(group.set_id, group.relic_count) for group in character.equipped_relic_sets] == [
        (101, 4)
    ]
    assert [(group.set_id, group.relic_count) for group in character.equipped_planar_sets] == [
        (301, 2)
    ]


@pytest.mark.parametrize("provider", ["hoyolab", "enka"])
@pytest.mark.parametrize("cavern_count", [2, 4])
def test_same_id_in_two_slot_categories_is_grouped_independently(provider, cavern_count):
    character, assets = set_case([(101, cavern_count + 2)], provider=provider)
    character.relics[-2].type = RelicType.PLANAR_SPHERE
    character.relics[-1].type = RelicType.LINK_ROPE
    if provider == "hoyolab":
        resolve_native_relic_sets(character, assets, Language.ENGLISH)
    build_equipped_relic_sets(character, assets, Language.ENGLISH)
    assert [(group.set_id, group.relic_count) for group in character.equipped_relic_sets] == [
        (101, cavern_count)
    ]
    assert [(group.set_id, group.relic_count) for group in character.equipped_planar_sets] == [
        (101, 2)
    ]
    restored = Character.model_validate_json(character.model_dump_json())
    assert restored.equipped_relic_sets == character.equipped_relic_sets
    assert restored.equipped_planar_sets == character.equipped_planar_sets


def test_rebuilding_after_planar_pair_becomes_invalid_clears_previous_projection():
    character, assets = set_case([(101, 4), (301, 2)])
    resolve_native_relic_sets(character, assets, Language.ENGLISH)
    build_equipped_relic_sets(character, assets, Language.ENGLISH)
    assert len(character.equipped_planar_sets) == 1
    character.relics[-1].type = RelicType.PLANAR_SPHERE
    build_equipped_relic_sets(character, assets, Language.ENGLISH)
    assert character.equipped_planar_sets == []
    assert [(group.set_id, group.relic_count) for group in character.equipped_relic_sets] == [
        (101, 4)
    ]
    character.relics.clear()
    build_equipped_relic_sets(character, assets, Language.ENGLISH)
    assert character.equipped_relic_sets == [] and character.equipped_planar_sets == []


def test_planar_unknown_name_diagnostics_use_the_planar_collection():
    character, assets = set_case([(301, 2)])
    del assets.lookup("text_map", "en")["set-301"]
    resolve_native_relic_sets(character, assets, Language.ENGLISH, AssetPolicy.BEST_EFFORT)
    with pytest.raises(MissingAssetError):
        build_equipped_relic_sets(character, assets, Language.ENGLISH)
    build_equipped_relic_sets(character, assets, Language.ENGLISH, AssetPolicy.BEST_EFFORT)
    assert character.equipped_relic_sets == []
    assert character.equipped_planar_sets[0].name is None
    assert "equipped_planar_sets.301.name" in character.missing_fields
    assert "equipped_relic_sets.301.name" not in character.missing_fields


@pytest.mark.parametrize("provider", ["hoyolab", "enka"])
@pytest.mark.parametrize("identifier", [101, 301])
def test_unknown_group_name_without_metadata_is_strict_or_explicitly_partial(provider, identifier):
    character, assets = set_case([(identifier, 2)], provider=provider)
    if provider == "hoyolab":
        resolve_native_relic_sets(character, assets, Language.ENGLISH)
    for relic in character.relics:
        relic.set_name = None
    with pytest.raises(MissingAssetError):
        build_equipped_relic_sets(character, None, Language.ENGLISH)
    build_equipped_relic_sets(character, None, Language.ENGLISH, AssetPolicy.BEST_EFFORT)
    collection = "equipped_planar_sets" if identifier == 301 else "equipped_relic_sets"
    group = getattr(character, collection)[0]
    assert group.set_id == identifier and group.name is None and group.relic_count == 2
    assert set(group.model_dump()) == {"set_id", "name", "relic_count"}
    assert f"{collection}.{identifier}.name" in character.missing_fields
    assert character.issues


def test_legacy_icon_is_discarded_without_dropping_other_unknown_inputs():
    payload = {
        "set_id": 301,
        "name": "Legacy planar fixture",
        "relic_count": 2,
        "icon": "https://example.invalid/legacy-set-icon.png",
        "future_metadata": {"value": 1},
    }
    original = copy.deepcopy(payload)
    group = EquippedRelicSet.model_validate(payload)
    assert "icon" not in group.model_dump() and "icon" not in group.model_extra
    assert not hasattr(group, "icon")
    assert group.model_extra["future_metadata"] == {"value": 1}
    assert payload == original
    restored = EquippedRelicSet.model_validate_json(group.model_dump_json())
    assert restored == group and "icon" not in restored.model_dump()
