"""Native traces report effective levels and may have ambiguous skill variants."""

from __future__ import annotations

import copy

import pytest

from hoyo import AssetStore
from hoyo.games.hsr.enums import TraceType
from hoyo.games.hsr.models.character import Trace
from hoyo.games.hsr.parsers.traces import parse_native_trace


def pela_skill(load_fixture, identifier=1106003):
    return next(
        skill
        for skill in load_fixture("hoyolab_pela_traces")["skills"]
        if int(skill["point_id"]) == identifier
    )


def test_native_pela_reports_effective_levels_with_rank_flags_and_stage_text(load_fixture):
    source = load_fixture("hoyolab_pela_traces")
    original = copy.deepcopy(source)
    traces = [parse_native_trace(raw) for raw in source["skills"]]

    assert source["id"] == 1106 and source["rank"] == 6
    assert [trace.level for trace in traces] == [3, 6, 12, 12, 1]
    assert [trace.boosted for trace in traces] == [True, True, True, True, False]
    assert [trace.name for trace in traces] == [
        "Frost Shot",
        "Frostbite",
        "Zone Suppression",
        "Data Collecting",
        "Preemptive Strike",
    ]
    assert "DEF is reduced by 42%" in traces[2].description
    assert all(trace.trained_level is None and trace.eidolon_bonus is None for trace in traces[:4])
    assert (traces[4].trained_level, traces[4].eidolon_bonus) == (1, 0)
    assert source == original


def test_native_level_twelve_is_neither_boosted_again_nor_clamped(load_fixture):
    raw = pela_skill(load_fixture)
    assets = AssetStore.from_tables({"skill_tree": {"1106003": {"maxLevel": 10}}})
    trace = parse_native_trace(raw, assets)

    assert trace.max_level == 10  # Metadata describes the trained cap.
    assert trace.level == 12 and trace.boosted
    assert trace.trained_level is None and trace.eidolon_bonus is None
    restored = Trace.model_validate_json(trace.model_dump_json())
    assert restored == trace
    assert parse_native_trace(raw, assets).level == 12


def test_text_comes_from_effective_level_even_when_another_level_is_first(load_fixture):
    raw = pela_skill(load_fixture)
    earlier = dict(raw["skill_stages"][0], level=10, name="Wrong level", desc="Earlier values")
    raw["skill_stages"].insert(0, earlier)
    trace = parse_native_trace(raw)

    assert trace.name == "Zone Suppression"
    assert "42%" in trace.description
    assert trace.skill_stages == raw["skill_stages"]


def test_different_same_level_variants_remain_explicit(load_fixture):
    raw = pela_skill(load_fixture)
    raw["skill_stages"].append(
        dict(
            raw["skill_stages"][0], skill_id="variant", name="Another variant", desc="Other effect"
        )
    )
    trace = parse_native_trace(raw)

    assert trace.name == trace.description == ""
    assert trace.skill_stages == raw["skill_stages"]
    assert len(trace.skill_stages) == 2


def test_same_text_variants_do_not_require_arbitrary_variant_selection(load_fixture):
    raw = pela_skill(load_fixture)
    raw["skill_stages"].append(dict(raw["skill_stages"][0], skill_id="same-text-variant"))
    trace = parse_native_trace(raw)

    assert trace.name == "Zone Suppression"
    assert trace.description == raw["skill_stages"][0]["desc"]
    assert len(trace.skill_stages) == 2


def test_unmatched_stage_level_does_not_supply_text(load_fixture):
    raw = pela_skill(load_fixture)
    raw["skill_stages"][0]["level"] = 10
    trace = parse_native_trace(raw)

    assert trace.name == trace.description == ""
    assert trace.level == 12
    assert trace.skill_stages[0]["level"] == 10


def test_missing_rank_flag_leaves_the_trained_level_unknown(load_fixture):
    raw = pela_skill(load_fixture)
    del raw["is_rank_work"]
    trace = parse_native_trace(raw)

    assert trace.level == 12
    assert trace.is_rank_work is None
    assert trace.trained_level is None and trace.eidolon_bonus is None


@pytest.mark.parametrize("maximum", [None, 0, -1, True, "10"])
def test_invalid_optional_cap_does_not_fail_or_clamp_native_trace(load_fixture, maximum):
    assets = AssetStore.from_tables({"skill_tree": {"1106003": {"maxLevel": maximum}}})
    trace = parse_native_trace(pela_skill(load_fixture), assets)

    assert trace.max_level is None
    assert trace.level == 12


@pytest.mark.parametrize("tables", [{}, {"skill_tree": {}}, {"skill_tree": {"1106003": None}}])
def test_missing_optional_tree_data_does_not_fail_native_trace(load_fixture, tables):
    trace = parse_native_trace(pela_skill(load_fixture), AssetStore.from_tables(tables))

    assert trace.max_level is None
    assert trace.level == 12


def test_native_tree_relations_and_source_fields_survive_round_trip(load_fixture):
    raw = pela_skill(load_fixture)
    trace = parse_native_trace(raw)
    restored = Trace.model_validate_json(trace.model_dump_json())

    assert restored.pre_point == raw["pre_point"]
    assert restored.remake == raw["remake"] == "Ultimate"
    assert restored.special_point_type == raw["special_point_type"] == "PointTypeNormal"
    assert restored.is_rank_work is True
    assert restored.raw_point_type == 2
    assert restored.type_description == "Ultimate"
    assert restored.icon_sources.hoyolab == raw["item_url"]


def test_unknown_point_type_remains_available_without_role_guessing(load_fixture):
    raw = pela_skill(load_fixture)
    raw["point_type"] = 999
    trace = parse_native_trace(raw)

    assert trace.type == TraceType.UNKNOWN
    assert trace.raw_point_type == 999
    assert trace.level == 12
