"""Native character normalization preserves source data and shared renderer access."""

from __future__ import annotations

import copy
import json
from decimal import Decimal

import pytest

from hoyo.core.locale import Language
from hoyo.games.hsr.enums import StatType
from hoyo.games.hsr.models.character import Eidolon
from hoyo.games.hsr.models.characters import EnkaCharacters, OwnedCharacters
from hoyo.games.hsr.parsers.characters import parse_enka_characters, parse_owner_characters


def native_payload(load_fixture, identifier=1506):
    payload = load_fixture("owner_avatar_info")["data"]
    payload["avatar_list"] = [
        entry for entry in payload["avatar_list"] if entry["id"] == identifier
    ]
    assert len(payload["avatar_list"]) == 1
    return payload


def public_payload(load_fixture, identifier=1506):
    payload = load_fixture("enka_showcase")
    payload["detailInfo"]["avatarDetailList"] = [
        entry
        for entry in payload["detailInfo"]["avatarDetailList"]
        if entry["avatarId"] == identifier
    ]
    assert len(payload["detailInfo"]["avatarDetailList"]) == 1
    return payload


def parse_native(payload, asset_store):
    return parse_owner_characters(payload, "800000001", Language.ENGLISH, assets=asset_store)


def observed_number(text):
    return float(Decimal(text.rstrip("%")) / (100 if text.endswith("%") else 1))


def test_additional_eidolon_keeps_a_colliding_standard_id_distinct(load_fixture, asset_store):
    payload = native_payload(load_fixture)
    raw = payload["avatar_list"][0]
    raw["rank"] = 1
    raw["ranks"][0]["is_unlocked"] = True
    standard = copy.deepcopy(raw["ranks"][0])
    # Synthetic additional rank tests the shared-ID schema; it does not claim
    # that this fixture character has an additional-rank gameplay mechanic.
    additional = {
        "id": standard["id"],
        "pos": 0,
        "name": "Additional rank fixture",
        "desc": "Additional rank text must remain separate from standard E1.",
        "icon": "https://example.invalid/additional-rank.png",
        "is_unlocked": True,
    }
    raw["ex_ranks"] = [additional]
    original = copy.deepcopy(payload)

    result = parse_native(payload, asset_store)
    character = result.characters[0]
    extra = character.affinitive_eidolons[0]
    assert isinstance(extra, Eidolon)
    assert extra.id == character.eidolons[0].id == standard["id"]
    assert extra.name == additional["name"]
    assert extra.description == additional["desc"]
    assert extra.icon_sources.preferred_url == additional["icon"]
    assert extra.unlocked
    assert character.eidolons[0].name == standard["name"]
    assert character.eidolons[0].description == standard["desc"]
    assert character.eidolons[0].icon_sources.preferred_url == standard["icon"]
    assert len(character.eidolons) == 6 and character.eidolons_unlocked == 1
    assert character.extra_eidolons[0].model_extra["desc"] == additional["desc"]
    assert payload == original

    restored = OwnedCharacters.model_validate_json(result.model_dump_json())
    assert restored.characters[0].affinitive_eidolons == character.affinitive_eidolons
    assert restored.characters[0].eidolons == character.eidolons


@pytest.mark.parametrize("assist", [None, False, True])
def test_native_assist_is_unknown_while_enka_schema_resolves_its_flag(
    load_fixture, asset_store, assist
):
    native = parse_native(native_payload(load_fixture), asset_store).characters[0]
    assert native.is_assist is None

    payload = public_payload(load_fixture)
    raw = payload["detailInfo"]["avatarDetailList"][0]
    raw.pop("_assist", None)
    if assist is not None:
        raw["_assist"] = assist
    original = copy.deepcopy(payload)
    result = parse_enka_characters(payload, Language.ENGLISH, asset_store)
    assert result.characters[0].is_assist is (False if assist is None else assist)
    assert payload == original
    restored = EnkaCharacters.model_validate_json(result.model_dump_json())
    assert restored.characters[0].is_assist is result.characters[0].is_assist


@pytest.mark.parametrize("sentinel_id", [0, "0"])
def test_exact_empty_servant_sentinel_becomes_none(load_fixture, asset_store, sentinel_id):
    payload = native_payload(load_fixture)
    payload["avatar_list"][0]["servant_detail"] = {
        "servant_id": sentinel_id,
        "servant_name": "",
        "servant_icon": "",
        "servant_properties": [],
        "servant_skills": [],
        "is_health_secret": False,
    }
    original = copy.deepcopy(payload)
    assert parse_native(payload, asset_store).characters[0].servant_detail is None
    assert payload == original


@pytest.mark.parametrize("meaningful", ["name", "health_secret", "unknown_field"])
def test_id_zero_servant_with_meaningful_data_is_retained(load_fixture, asset_store, meaningful):
    payload = native_payload(load_fixture)
    servant = {
        "servant_id": "0",
        "servant_name": "",
        "servant_icon": "",
        "servant_properties": [],
        "servant_skills": [],
        "is_health_secret": False,
    }
    if meaningful == "name":
        servant["servant_name"] = "Partial companion fixture"
    elif meaningful == "health_secret":
        servant["is_health_secret"] = True
    else:
        servant["future_companion_data"] = {"present": True}
    payload["avatar_list"][0]["servant_detail"] = servant
    result = parse_native(payload, asset_store)
    companion = result.characters[0].servant_detail
    assert companion is not None and companion.id == 0
    if meaningful == "name":
        assert companion.name == servant["servant_name"]
    elif meaningful == "health_secret":
        assert companion.is_health_secret
    else:
        assert companion.model_extra["future_companion_data"] == {"present": True}
    restored = OwnedCharacters.model_validate_json(result.model_dump_json())
    assert restored.characters[0].servant_detail == companion


def test_real_cyrene_companion_retains_properties_skills_and_variants(load_fixture, asset_store):
    payload = native_payload(load_fixture, identifier=1415)
    source = copy.deepcopy(payload["avatar_list"][0]["servant_detail"])
    result = parse_native(payload, asset_store)
    companion = result.characters[0].servant_detail
    assert companion is not None
    assert (companion.id, companion.name) == (11415, "Demiurge")
    assert len(companion.properties) == len(source["servant_properties"])
    assert len(companion.skills) == len(source["servant_skills"]) == 2
    assert companion.properties[0].final == source["servant_properties"][0]["final"]
    assert companion.skills[0].point_id == source["servant_skills"][0]["point_id"]
    assert (
        companion.skills[0].model_extra["skill_stages"]
        == source["servant_skills"][0]["skill_stages"]
    )
    restored = OwnedCharacters.model_validate_json(result.model_dump_json())
    assert restored.characters[0].servant_detail == companion


def test_display_and_set_helpers_preserve_every_native_numeric_observation(
    load_fixture, asset_store
):
    payload = native_payload(load_fixture)
    original = copy.deepcopy(payload)
    source = payload["avatar_list"][0]
    result = parse_native(payload, asset_store)
    character = result.characters[0]
    stats = {stat.property_id: stat for stat in character.stats.values()}
    for raw in source["properties"]:
        stat = stats[raw["property_type"]]
        assert stat.value == observed_number(raw["final"])
        assert stat.base_value == observed_number(raw["base"])
        assert stat.added_value == observed_number(raw["add"])
        assert stat.raw_value == raw["final"]
    assert character.stats[StatType.SPD].value == 204
    assert character.stats[StatType.SPD].formatted_value == "204.00"
    assert character.stats[StatType.SPD].raw_value == "204"
    # Independently truncated source totals are authoritative, including this split.
    attack = character.stats[StatType.ATK]
    assert (attack.base_value, attack.added_value, attack.value) == (864, 778, 1643)
    assert attack.formatted_value == "1643"

    for relic, raw in zip(character.relics, source["relics"] + source["ornaments"], strict=True):
        assert relic.name == raw["name"] and relic.icon == raw["icon"]
        assert relic.main_stat.value == observed_number(raw["main_property"]["value"])
        for substat, observed in zip(relic.sub_stats, raw["properties"], strict=True):
            assert substat.value == observed_number(observed["value"])
            assert substat.raw_value == observed["value"]
            assert substat.roll_count == observed["times"]
            assert substat.upgrade_count == max(observed["times"] - 1, 0)
        assert not relic.stats_derived

    groups = {group.set_id: group for group in character.equipped_relic_sets}
    planar_groups = {group.set_id: group for group in character.equipped_planar_sets}
    assert set(groups) == {129}
    assert set(planar_groups) == {325}
    assert (groups[129].name, groups[129].relic_count) == ("Ever-Glorious Magical Girl", 4)
    assert (planar_groups[325].name, planar_groups[325].relic_count) == ("Punklorde Stage Zero", 2)
    assert all(
        set(group.model_dump()) == {"set_id", "name", "relic_count"}
        for group in [*groups.values(), *planar_groups.values()]
    )
    assert character.icons["avatar"] == character.icons["round"]
    assert character.icons["portrait"] == character.icons["gacha"]
    assert character.icons["round"].preferred_url == source["icon"]
    assert character.icons["gacha"].preferred_url == source["image"]
    assert character.figure_path == source["figure_path"]
    assert character.icons["card"].preferred_url == source["figure_path"]
    assert payload == original

    serialized = character.model_dump(mode="json")
    assert {"max_level", "highest_dmg_bonus_stat"} <= serialized.keys()
    assert {"main_stat", "sub_stats"} <= serialized["relics"][0].keys()
    assert {"is_percentage", "formatted_value"} <= serialized["stats"]["Speed"].keys()
    assert all(
        set(group) == {"set_id", "name", "relic_count"}
        for group in serialized["equipped_relic_sets"] + serialized["equipped_planar_sets"]
    )
    restored = OwnedCharacters.model_validate_json(result.model_dump_json())
    assert restored.characters[0].equipped_relic_sets == character.equipped_relic_sets
    assert restored.characters[0].equipped_planar_sets == character.equipped_planar_sets
    assert restored.characters[0].stats == character.stats
    assert restored.characters[0].icons == character.icons


@pytest.mark.parametrize("provider", ["hoyolab", "enka"])
@pytest.mark.parametrize("enhancement_id", [0, 1])
def test_enhancement_round_trip_does_not_leave_a_duplicate_extra_flag(
    load_fixture, asset_store, provider, enhancement_id
):
    # Synthetic flags exercise the adapter contract without asserting that this
    # fixture character actually has an enhanced gameplay form.
    if provider == "hoyolab":
        payload = native_payload(load_fixture)
        payload["avatar_list"][0]["cur_enhanced_id"] = enhancement_id
        result = parse_native(payload, asset_store)
    else:
        payload = public_payload(load_fixture)
        payload["detailInfo"]["avatarDetailList"][0]["enhancedId"] = enhancement_id
        result = parse_enka_characters(payload, Language.ENGLISH, asset_store)
    character = result.characters[0]
    assert character.enhancement_id == enhancement_id
    assert character.enhanced is (enhancement_id > 0)
    assert "enhanced" not in character.model_extra
    restored = type(result).model_validate_json(result.model_dump_json())
    assert "enhanced" not in restored.characters[0].model_extra
    assert restored.characters[0] == character


@pytest.mark.parametrize("provider", ["hoyolab", "enka"])
def test_both_provider_parsers_serialize_cavern_and_planar_sets_separately(
    load_fixture, asset_store, provider
):
    if provider == "hoyolab":
        result = parse_native(native_payload(load_fixture), asset_store)
    else:
        result = parse_enka_characters(public_payload(load_fixture), Language.ENGLISH, asset_store)
    character = result.characters[0]
    assert [(group.set_id, group.relic_count) for group in character.equipped_relic_sets] == [
        (129, 4)
    ]
    assert [(group.set_id, group.relic_count) for group in character.equipped_planar_sets] == [
        (325, 2)
    ]
    serialized = character.model_dump(mode="json")
    assert [group["set_id"] for group in serialized["equipped_relic_sets"]] == [129]
    assert [group["set_id"] for group in serialized["equipped_planar_sets"]] == [325]
    assert all(
        set(group) == {"set_id", "name", "relic_count"}
        for group in serialized["equipped_relic_sets"] + serialized["equipped_planar_sets"]
    )
    restored = type(result).model_validate_json(result.model_dump_json())
    assert restored.characters[0].equipped_relic_sets == character.equipped_relic_sets
    assert restored.characters[0].equipped_planar_sets == character.equipped_planar_sets


@pytest.mark.parametrize("provider", ["hoyolab", "enka"])
def test_old_serialized_group_icons_cannot_reappear_in_either_collection(
    load_fixture, asset_store, provider
):
    if provider == "hoyolab":
        result = parse_native(native_payload(load_fixture), asset_store)
    else:
        result = parse_enka_characters(public_payload(load_fixture), Language.ENGLISH, asset_store)
    payload = result.model_dump(mode="json")
    original = result.characters[0]
    for collection in ("equipped_relic_sets", "equipped_planar_sets"):
        for group in payload["characters"][0][collection]:
            group["icon"] = "https://example.invalid/legacy-set-icon.png"
    restored = type(result).model_validate_json(json.dumps(payload))
    character = restored.characters[0]
    for collection in ("equipped_relic_sets", "equipped_planar_sets"):
        assert getattr(character, collection) == getattr(original, collection)
        for group in getattr(character, collection):
            assert set(group.model_dump()) == {"set_id", "name", "relic_count"}
            assert "icon" not in group.model_extra and not hasattr(group, "icon")
    # Removing set-summary artwork must not remove any other artwork contract.
    assert character.icon == original.icon
    assert character.icons == original.icons
    assert character.relics[0].icon == original.relics[0].icon
