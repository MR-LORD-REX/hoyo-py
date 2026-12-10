"""Regression coverage for Enka rank levels, forms, and derived card components."""

from __future__ import annotations

import copy

import pytest

from hoyo._vendor.enka_hsr.enrichment import EnkaEnrichment
from hoyo.core.locale import Language
from hoyo.games.hsr.enums import RelicType, StatType
from hoyo.games.hsr.models.character import Character, Relic, Trace
from hoyo.games.hsr.parsers.characters import _TextMap, parse_enka_characters


def select_character(load_fixture, identifier=1506, rank=None):
    payload = load_fixture("enka_showcase")
    entry = next(
        item for item in payload["detailInfo"]["avatarDetailList"] if item["avatarId"] == identifier
    )
    payload["detailInfo"]["avatarDetailList"] = [entry]
    if rank is not None:
        entry["rank"] = rank
    return payload


def enrichment(asset_store):
    return EnkaEnrichment(
        asset_store.enka_view(), _TextMap(asset_store.lookup("text_map", Language.ENGLISH.value))
    )


@pytest.mark.parametrize("identifier", [1506, 1502])
@pytest.mark.parametrize("rank,elation_level", [(3, 11), (5, 12)])
def test_rank_bonuses_match_exact_points_and_accumulate(
    load_fixture, asset_store, identifier, rank, elation_level
):
    payload = select_character(load_fixture, identifier, rank)
    original = copy.deepcopy(payload)
    character = parse_enka_characters(payload, Language.ENGLISH, asset_store).characters[0]
    traces = {trace.id: trace for trace in character.traces}

    basic = traces[identifier * 1000 + 1]
    assert (basic.trained_level, basic.eidolon_bonus, basic.level) == (6, 1, 7)
    assert basic.max_level == 6  # The trained cap is not the effective rank-boosted cap.
    assert basic.boosted
    assert traces[identifier * 1000 + 2].level == 12
    assert traces[identifier * 1000 + 3].level == (10 if rank == 3 else 12)
    assert traces[identifier * 1000 + 4].level == (10 if rank == 3 else 12)

    # Both E3 and E5 say Elation Skill Lv. +1; the website's Object.assign merge
    # currently overwrites the duplicate key, while the rank effects accumulate.
    elation = traces[identifier * 1000 + 420]
    assert elation.trained_level == 10
    assert elation.eidolon_bonus == rank // 2
    assert elation.level == elation_level
    assert payload == original


def test_repeated_enrichment_and_json_round_trip_do_not_add_levels_twice(load_fixture, asset_store):
    payload = select_character(load_fixture, rank=5)
    character = parse_enka_characters(payload, Language.ENGLISH, asset_store).characters[0]
    expected = {
        trace.id: (trace.trained_level, trace.eidolon_bonus, trace.level, trace.boosted)
        for trace in character.traces
    }
    expected_stats = {kind: stat.value for kind, stat in character.stats.items()}

    for _ in range(2):
        character = Character.model_validate_json(character.model_dump_json())
        enrichment(asset_store)._post_process_character(character)
        assert len(character.eidolons) == 6
        assert {
            trace.id: (trace.trained_level, trace.eidolon_bonus, trace.level, trace.boosted)
            for trace in character.traces
        } == expected
        assert {kind: stat.value for kind, stat in character.stats.items()} == expected_stats

    character.eidolons_unlocked = 0
    enrichment(asset_store)._post_process_character(character)
    assert all(trace.level == trace.trained_level for trace in character.traces)
    assert all(not trace.boosted and trace.eidolon_bonus == 0 for trace in character.traces)


@pytest.mark.parametrize(
    "point_id,enhanced,exact_bonus,expected_bonus",
    [
        (11005001, True, None, 1),
        (11005001, False, None, 0),
        (11307001, True, None, 0),
        (11005001, True, 2, 2),
    ],
)
def test_enhanced_point_compatibility_mapping_is_scoped_and_exact_first(
    asset_store, point_id, enhanced, exact_bonus, expected_bonus
):
    view = asset_store.enka_view()
    view.skill_tree_data[str(point_id)] = copy.deepcopy(view.skill_tree_data["1506001"])
    # Captured Kafka base E3 keys; the modern enhanced tree prefixes these with "1".
    levels = {"1005001": 1, "1005002": 2}
    if exact_bonus is not None:
        levels[str(point_id)] = exact_bonus
    view.eidolon_data["100503"] = {"SkillAddLevelList": levels}
    processor = EnkaEnrichment(view, _TextMap(asset_store.lookup("text_map", "en")))
    trace = Trace(id=point_id, level=6)

    processor._post_process_trace(trace, [100503], enhanced, character_id=1005)
    assert trace.trained_level == 6
    assert trace.eidolon_bonus == expected_bonus
    assert trace.level == 6 + expected_bonus
    assert trace.boosted is (expected_bonus > 0)


@pytest.mark.parametrize(
    "fields,expected_flag,expected_id",
    [
        ({"enhancedId": 0}, False, 0),
        ({"enhancedId": 1}, True, 1),
        ({"enhancedId": 2}, True, 2),
        ({"enhancement_id": 1}, True, 1),
        ({"enhanceId": True}, True, None),
        ({"enhanced": True}, True, None),
    ],
)
def test_enhancement_identifier_is_typed_without_losing_legacy_flags(
    fields, expected_flag, expected_id
):
    payload = {"avatarId": 1005, "level": 80, "skillTreeList": [], **fields}
    original = copy.deepcopy(payload)
    character = Character.model_validate(payload)
    assert character.enhanced is expected_flag
    assert character.enhancement_id == expected_id
    assert "enhancedId" not in character.model_extra
    restored = Character.model_validate_json(character.model_dump_json())
    assert (restored.enhanced, restored.enhancement_id) == (expected_flag, expected_id)
    assert payload == original


def test_enhanced_flag_keeps_base_rank_identity(load_fixture, asset_store):
    payload = select_character(load_fixture)
    # Synthetic enhancement flag tests model handling; it does not claim that
    # Silver Wolf has an enhanced form. The base RankIDList remains authoritative.
    payload["detailInfo"]["avatarDetailList"][0]["enhancedId"] = 1
    character = parse_enka_characters(payload, Language.ENGLISH, asset_store).characters[0]
    assert character.enhanced and character.enhancement_id == 1
    assert [eidolon.id for eidolon in character.eidolons] == [
        150601,
        150602,
        150603,
        150604,
        150605,
        150606,
    ]


@pytest.mark.parametrize("with_cone", [True, False])
def test_precise_base_and_bonus_components_are_available(load_fixture, asset_store, with_cone):
    payload = select_character(load_fixture)
    if not with_cone:
        payload["detailInfo"]["avatarDetailList"][0]["equipment"] = None
    character = parse_enka_characters(payload, Language.ENGLISH, asset_store).characters[0]
    bases = [2212.056, 864.36, 1184.085, 110] if with_cone else [1047.816, 388.08, 654.885, 110]
    for kind, expected in zip(
        [StatType.MAX_HP, StatType.ATK, StatType.DEF, StatType.SPD], bases, strict=True
    ):
        stat = character.stats[kind]
        assert stat.base_value == pytest.approx(expected)
        assert stat.added_value == pytest.approx(stat.value - expected)
    if with_cone:
        assert character.stats[StatType.ATK].added_value == pytest.approx(633.789523)
        assert character.stats[StatType.SPD].added_value == pytest.approx(77.732)
    assert character.stats[StatType.CRIT_RATE].base_value is None


def test_additional_eidolon_icon_source_does_not_collide_with_standard_id():
    character = Character.model_validate(
        {
            "avatarId": 1308,
            "level": 80,
            "skillTreeList": [],
            "rank": 1,
            "eidolons": [{"id": 130801, "icon": "standard.png", "unlocked": True}],
            "exRankList": [130801],
        }
    )
    extra = character.affinitive_eidolons[0]
    expected = (
        "https://enka.network/ui/hsr/SpriteOutput/SkillIcons/Avatar/1308/"
        "SkillIcon_1308_ExRank01.png"
    )
    assert extra.icon == extra.icon_sources.enka == extra.icon_sources.preferred_url == expected
    assert extra.icon != character.eidolons[0].icon
    assert extra.unlocked and character.eidolons_unlocked == 1
    restored = Character.model_validate_json(character.model_dump_json())
    assert restored.affinitive_eidolons[0].icon_sources.preferred_url == expected


def test_planar_slot_canonical_names_keep_numeric_and_legacy_compatibility():
    assert RelicType(5).name == "PLANAR_SPHERE"
    assert RelicType(6).name == "LINK_ROPE"
    assert RelicType.ROPE is RelicType.PLANAR_SPHERE
    assert RelicType.ORBIT is RelicType.LINK_ROPE
    relic = Relic(id=63065, level=15, type=RelicType.PLANAR_SPHERE, stats=[])
    assert relic.model_dump()["type"] == 5
    assert Relic.model_validate_json(relic.model_dump_json()).type is RelicType.PLANAR_SPHERE
