"""Enka missing affix blocks must be reconstructed completely or reported."""

from __future__ import annotations

import copy

import pytest

from hoyo import AssetPolicy
from hoyo.core.locale import Language
from hoyo.errors import MissingAssetError, ResponseValidationError
from hoyo.games.hsr.enums import StatType
from hoyo.games.hsr.models.character import Character, Relic
from hoyo.games.hsr.parsers.characters import parse_enka_characters, parse_owner_characters


@pytest.fixture(autouse=True)
def complete_affix_tables(load_fixture, asset_store):
    # The old calculation fixture omitted unused affix groups. Add the captured
    # official tables now that reconstructing missing numerical blocks needs them.
    source = load_fixture("official_asset_sources")["sources"]["promotions"]
    metadata = asset_store.table("promotions")["relic"]
    metadata["mainAffix"] = copy.deepcopy(source["MainAffix"])
    metadata["subAffix"] = copy.deepcopy(source["SubAffix"])


def missing_head(load_fixture):
    payload = load_fixture("enka_showcase")
    payload["detailInfo"]["avatarDetailList"] = payload["detailInfo"]["avatarDetailList"][:1]
    relic = payload["detailInfo"]["avatarDetailList"][0]["relicList"][0]
    relic["_flat"]["props"] = []
    return payload, relic


@pytest.mark.parametrize("missing_block", [False, True])
def test_complete_affix_metadata_recovers_absent_numeric_block(
    load_fixture, asset_store, missing_block
):
    original = load_fixture("enka_showcase")
    baseline = parse_enka_characters(original, Language.ENGLISH, asset_store).characters[0]
    payload, raw_relic = missing_head(load_fixture)
    if missing_block:
        del raw_relic["_flat"]
    unchanged = copy.deepcopy(payload)

    character = parse_enka_characters(payload, Language.ENGLISH, asset_store).characters[0]
    relic = character.relics[0]
    assert relic.stats_derived
    assert relic.main_stat.type == StatType.HP_DELTA
    assert relic.main_stat.value == pytest.approx(705.6)
    assert {stat.type: stat.value for stat in relic.sub_stats} == pytest.approx(
        {
            StatType.ATK_DELTA: 33.870038,
            StatType.ATK_BOOST: 0.07344,
            StatType.SPEED_DELTA: 9.5,
            StatType.CRIT_DMG: 0.0648,
        },
        abs=1e-7,
    )
    assert {kind: stat.value for kind, stat in character.stats.items()} == pytest.approx(
        {kind: stat.value for kind, stat in baseline.stats.items()}, abs=1e-4
    )
    assert not character.issues and not character.missing_fields
    assert payload == unchanged
    restored = Character.model_validate_json(character.model_dump_json())
    assert restored.relics[0].stats_derived
    assert restored.relics[0].stats == relic.stats


def test_nonempty_observed_boundary_values_are_not_reconstructed(load_fixture, asset_store):
    payload, relic = missing_head(load_fixture)
    relic["_flat"]["props"] = [
        {"type": "HPDelta", "value": 705.5999999999999},
        {"type": "DefenceAddedRatio", "value": 0.13499999999999998},
    ]
    # Numeric observations do not require re-inversion through possibly noisy coefficients.
    asset_store.table("promotions")["relic"]["subAffix"]["5"]["2"]["BaseValue"] = float("nan")
    result = parse_enka_characters(payload, Language.ENGLISH, asset_store).characters[0]
    observed = result.relics[0]
    assert [stat.value for stat in observed.stats] == [705.5999999999999, 0.13499999999999998]
    assert not observed.stats_derived


@pytest.mark.parametrize(
    "corruption",
    [
        "main_id_missing",
        "main_id_unknown",
        "sub_list_missing",
        "sub_id_unknown",
        "duplicate_sub_id",
        "partial_sub_list",
        "zero_count",
        "negative_count",
        "excess_count",
        "negative_step",
        "excess_step",
        "negative_level",
        "excess_level",
        "main_group_missing",
        "sub_group_missing",
        "main_coefficient_negative",
        "sub_coefficient_nan",
        "step_coefficient_infinite",
        "coefficient_boolean",
        "coefficient_string",
        "unknown_property",
        "duplicate_property",
    ],
)
def test_unresolved_fallback_fails_strict_and_reports_partial(
    load_fixture, asset_store, corruption
):
    payload, relic = missing_head(load_fixture)
    meta = asset_store.table("promotions")["relic"]
    relic_meta = asset_store.table("relic")[str(relic["tid"])]
    first = relic["subAffixList"][0]
    if corruption == "main_id_missing":
        del relic["mainAffixId"]
    elif corruption == "main_id_unknown":
        relic["mainAffixId"] = 999
    elif corruption == "sub_list_missing":
        del relic["subAffixList"]
    elif corruption == "sub_id_unknown":
        first["affixId"] = 999
    elif corruption == "duplicate_sub_id":
        relic["subAffixList"][1]["affixId"] = first["affixId"]
    elif corruption == "partial_sub_list":
        relic["subAffixList"].pop()
    elif corruption == "zero_count":
        first["cnt"] = 0
    elif corruption == "negative_count":
        first["cnt"] = -1
    elif corruption == "excess_count":
        first["cnt"] = 7
    elif corruption == "negative_step":
        first["step"] = -1
    elif corruption == "excess_step":
        first["step"] = 2 * first["cnt"] + 1
    elif corruption == "negative_level":
        relic["level"] = -1
    elif corruption == "excess_level":
        relic["level"] = 16
    elif corruption == "main_group_missing":
        del relic_meta["MainAffixGroup"]
    elif corruption == "sub_group_missing":
        del meta["subAffix"]["5"]
    elif corruption == "main_coefficient_negative":
        meta["mainAffix"]["51"]["1"]["LevelAdd"] = -1
    elif corruption == "sub_coefficient_nan":
        meta["subAffix"]["5"]["2"]["BaseValue"] = float("nan")
    elif corruption == "step_coefficient_infinite":
        meta["subAffix"]["5"]["2"]["StepValue"] = float("inf")
    elif corruption == "coefficient_boolean":
        meta["subAffix"]["5"]["2"]["BaseValue"] = True
    elif corruption == "coefficient_string":
        meta["subAffix"]["5"]["2"]["BaseValue"] = "16.935019"
    elif corruption == "unknown_property":
        meta["subAffix"]["5"]["2"]["Property"] = "UnknownProperty"
    elif corruption == "duplicate_property":
        meta["subAffix"]["5"]["5"]["Property"] = meta["subAffix"]["5"]["2"]["Property"]

    with pytest.raises(MissingAssetError):
        parse_enka_characters(payload, Language.ENGLISH, asset_store)
    partial = parse_enka_characters(payload, Language.ENGLISH, asset_store, AssetPolicy.BEST_EFFORT)
    character = partial.characters[0]
    assert partial.meta.issues and character.issues
    assert character.name == "Silver Wolf LV.999"  # Available identity still enriches.
    assert f"relics.{relic['tid']}.stats" in character.missing_fields
    assert not character.stats
    assert not character.relics[0].stats
    assert not character.relics[0].stats_derived


def test_shared_model_and_native_empty_substats_do_not_trigger_enka_fallback(
    load_fixture, asset_store
):
    empty = Relic(id=61291, type=1)
    assert empty.stats == [] and not empty.stats_derived
    payload = load_fixture("owner_avatar_info")["data"]
    payload["avatar_list"][0]["relics"][0]["properties"] = []
    result = parse_owner_characters(payload, "800000001", Language.ENGLISH, assets=asset_store)
    assert len(result.characters[0].relics[0].stats) == 1
    assert not result.characters[0].relics[0].stats_derived


@pytest.mark.parametrize("field", ["level", "mainAffixId", "affixId", "cnt", "step"])
@pytest.mark.parametrize("policy", [AssetPolicy.STRICT, AssetPolicy.BEST_EFFORT])
def test_boolean_inputs_remain_schema_errors(load_fixture, asset_store, field, policy):
    payload, relic = missing_head(load_fixture)
    target = relic if field in {"level", "mainAffixId"} else relic["subAffixList"][0]
    target[field] = True
    with pytest.raises(ResponseValidationError):
        parse_enka_characters(payload, Language.ENGLISH, asset_store, policy)
