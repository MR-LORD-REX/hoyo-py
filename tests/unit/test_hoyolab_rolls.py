"""Reported initial rolls and custom preferences have distinct, preserved semantics."""

import copy

import pytest

from hoyo import AssetPolicy, AssetStore, StatType
from hoyo.errors import MissingAssetError, ResponseValidationError
from hoyo.games.hsr.models.character import Character, Relic, RelicSubAffix, Stat
from hoyo.games.hsr.parsers.rolls import (
    apply_native_preferences,
    attach_enka_roll_counts,
    canonical_substat_type,
)

PROPERTY_TYPES = {
    1: StatType.MAX_HP,
    5: StatType.CRIT_RATE,
    27: StatType.HP_DELTA,
    32: StatType.HP_BOOST,
    33: StatType.ATK_BOOST,
    51: StatType.SPEED_DELTA,
    52: StatType.CRIT_RATE_BASE,
    53: StatType.CRIT_DMG_BASE,
    56: StatType.EFFECT_HIT_RATE_BASE,
    57: StatType.EFFECT_RES_BASE,
    59: StatType.BREAK_EFFECT_BASE,
}


def character_with_counts(values, *, provider="hoyolab"):
    return Character(
        id=1506,
        level=80,
        traces=[],
        provider=provider,
        relics=[
            Relic(
                id=61291,
                type=1,
                stats=[Stat(type=StatType.HP_DELTA, value=705, raw_value="705")]
                + [
                    Stat(type=kind, value=0.064, raw_value="6.4%", roll_count=count)
                    for kind, count in values
                ],
            )
        ],
    )


def config(recommended, custom=None, *, valid=False):
    return {
        "recommend_relic_properties": recommended,
        "custom_relic_properties": [] if custom is None else custom,
        "is_custom_property_valid": valid,
    }


@pytest.mark.parametrize(
    "source,expected",
    [
        (StatType.CRIT_RATE_BASE, StatType.CRIT_RATE),
        (StatType.CRIT_DMG_BASE, StatType.CRIT_DMG),
        (StatType.EFFECT_HIT_RATE_BASE, StatType.EFFECT_HIT_RATE),
        (StatType.EFFECT_RES_BASE, StatType.EFFECT_RES),
        (StatType.BREAK_EFFECT_BASE, StatType.BREAK_EFFECT),
        (StatType.HP_DELTA, StatType.HP_DELTA),
        (StatType.HP_BOOST, StatType.HP_BOOST),
        (StatType.ATK_DELTA, StatType.ATK_DELTA),
        (StatType.ATK_BOOST, StatType.ATK_BOOST),
        (StatType.DEF_DELTA, StatType.DEF_DELTA),
        (StatType.DEF_BOOST, StatType.DEF_BOOST),
        (StatType.SPEED_DELTA, StatType.SPEED_DELTA),
        (StatType.HEALING_BOOST_BASE, StatType.HEALING_BOOST_BASE),
        (StatType.ENERGY_REGEN_RATE_BASE, StatType.ENERGY_REGEN_RATE_BASE),
        ("hoyolab:999", "hoyolab:999"),
    ],
)
def test_substat_canonicalization_is_an_explicit_whitelist(source, expected):
    assert canonical_substat_type(source) == expected
    assert canonical_substat_type(str(source)) == expected


def test_preferred_counts_include_initial_rolls_and_preserve_raw_data():
    character = character_with_counts(
        [
            (StatType.CRIT_RATE_BASE, 3),
            (StatType.CRIT_DMG, 4),
            (StatType.SPEED_DELTA, 5),
        ]
    )
    raw = config([52, 53, 51])
    original = copy.deepcopy(raw)
    before = [(stat.value, stat.raw_value, stat.roll_count) for stat in character.relics[0].stats]
    apply_native_preferences(character, raw, PROPERTY_TYPES)
    prefs = character.preferred_stats
    assert prefs.selected == [StatType.CRIT_RATE, StatType.CRIT_DMG, StatType.SPEED_DELTA]
    assert prefs.counts == {StatType.CRIT_RATE: 3, StatType.CRIT_DMG: 4, StatType.SPEED_DELTA: 5}
    assert prefs.total == 12 and prefs.source == "recommended"
    assert raw == original
    assert [
        (stat.value, stat.raw_value, stat.roll_count) for stat in character.relics[0].stats
    ] == before
    assert character.relics[0].sub_stats[0].upgrade_count == 2
    assert "upgrade_count" not in character.relics[0].sub_stats[0].model_dump()
    restored = Character.model_validate_json(character.model_dump_json())
    assert restored.preferred_stats == prefs


def test_valid_empty_custom_selection_does_not_fall_back():
    character = character_with_counts([(StatType.CRIT_RATE, 4)])
    apply_native_preferences(character, config([52], [], valid=True), PROPERTY_TYPES)
    prefs = character.preferred_stats
    assert prefs.recommended == [StatType.CRIT_RATE]
    assert prefs.custom == prefs.selected == []
    assert prefs.is_custom_valid and prefs.source == "custom"
    assert prefs.counts == {} and prefs.total == 0


@pytest.mark.parametrize(
    "valid,selected,total", [(False, StatType.SPEED_DELTA, 5), (True, StatType.CRIT_RATE, 3)]
)
def test_custom_validity_selects_the_reported_list(valid, selected, total):
    character = character_with_counts([(StatType.CRIT_RATE, 3), (StatType.SPEED_DELTA, 5)])
    apply_native_preferences(character, config([51], [52], valid=valid), PROPERTY_TYPES)
    assert character.preferred_stats.selected == [selected]
    assert character.preferred_stats.total == total


def test_canonical_aliases_are_deduplicated_in_original_preference_order():
    character = character_with_counts([(StatType.CRIT_RATE, 2), (StatType.CRIT_DMG, 3)])
    apply_native_preferences(character, config([53, 52, 53, 5]), PROPERTY_TYPES)
    assert character.preferred_stats.recommended == [StatType.CRIT_DMG, StatType.CRIT_RATE]
    assert character.preferred_stats.total == 5


def test_missing_selected_counts_are_unknown_not_zero():
    character = character_with_counts([(StatType.CRIT_RATE, None), (StatType.SPEED_DELTA, 3)])
    apply_native_preferences(character, config([52, 51, 33]), PROPERTY_TYPES)
    assert character.preferred_stats.counts == {
        StatType.CRIT_RATE: None,
        StatType.SPEED_DELTA: 3,
        StatType.ATK_BOOST: 0,
    }
    assert character.preferred_stats.total is None


def test_missing_unselected_counts_do_not_poison_a_known_total():
    character = character_with_counts([(StatType.CRIT_RATE, 2), (StatType.CRIT_DMG, None)])
    apply_native_preferences(character, config([52]), PROPERTY_TYPES)
    assert character.preferred_stats.counts == {StatType.CRIT_RATE: 2}
    assert character.preferred_stats.total == 2


def test_absent_selected_type_is_known_zero_and_no_config_is_none():
    character = character_with_counts([(StatType.CRIT_RATE, 2)])
    apply_native_preferences(character, config([33]), PROPERTY_TYPES)
    assert character.preferred_stats.counts == {StatType.ATK_BOOST: 0}
    assert character.preferred_stats.total == 0
    apply_native_preferences(character, None, PROPERTY_TYPES)
    assert character.preferred_stats is None


def test_flat_and_percentage_hp_preferences_remain_distinct():
    character = character_with_counts([(StatType.HP_DELTA, 4), (StatType.HP_BOOST, 2)])
    apply_native_preferences(character, config([27, 32, 1]), PROPERTY_TYPES)
    assert character.preferred_stats.counts == {
        StatType.HP_DELTA: 4,
        StatType.HP_BOOST: 2,
        StatType.MAX_HP: 0,
    }
    assert character.preferred_stats.total == 6


def test_unknown_preference_mapping_is_strict_or_preserved_with_an_issue():
    character = character_with_counts([("hoyolab:999", 3)])
    with pytest.raises(MissingAssetError):
        apply_native_preferences(character, config([999]), PROPERTY_TYPES)
    apply_native_preferences(character, config([999]), PROPERTY_TYPES, AssetPolicy.BEST_EFFORT)
    assert character.preferred_stats.selected == ["hoyolab:999"]
    assert character.preferred_stats.counts == {"hoyolab:999": 3}
    assert character.preferred_stats.total == 3
    assert character.issues and "preferred_stats.property_mapping" in character.missing_fields


@pytest.mark.parametrize(
    "raw",
    [
        {"recommend_relic_properties": None},
        {"recommend_relic_properties": [True]},
        {"recommend_relic_properties": ["not-an-id"]},
        {"is_custom_property_valid": "true"},
    ],
)
def test_malformed_preferences_remain_schema_errors(raw):
    with pytest.raises(ResponseValidationError):
        apply_native_preferences(character_with_counts([]), raw, PROPERTY_TYPES)


def enka_case():
    character = character_with_counts(
        [
            (StatType.CRIT_DMG, None),
            (StatType.SPEED_DELTA, None),
            (StatType.ATK_BOOST, None),
        ],
        provider="enka",
    )
    character.relics[0].sub_affix_list = [
        RelicSubAffix(id=7, cnt=4, step=5),
        RelicSubAffix(id=9, cnt=3, step=2),
        RelicSubAffix(id=5, cnt=1),
    ]
    assets = AssetStore.from_tables(
        {
            "relic": {"61291": {"SubAffixGroup": 5}},
            "promotions": {
                "relic": {
                    "subAffix": {
                        "5": {
                            "7": {"Property": "SpeedDelta"},
                            "9": {"Property": "CriticalDamageBase"},
                            "5": {"Property": "AttackAddedRatio"},
                        }
                    }
                }
            },
        }
    )
    return character, assets


def test_enka_counts_join_properties_not_positions_or_quality_steps():
    character, assets = enka_case()
    before = [(stat.type, stat.value, stat.raw_value) for stat in character.relics[0].stats]
    attach_enka_roll_counts(character, assets)
    assert [stat.roll_count for stat in character.relics[0].sub_stats] == [3, 4, 1]
    assert character.relics[0].sub_stats[2].upgrade_count == 0
    assert character.relics[0].main_stat.roll_count is None
    assert [(stat.type, stat.value, stat.raw_value) for stat in character.relics[0].stats] == before
    assert character.preferred_stats is None  # Enka supplies no native preference config.
    assert not character.issues


@pytest.mark.parametrize("metadata", ["none", "old", "missing_group"])
def test_unavailable_enka_affix_metadata_does_not_infer_counts_or_fail(metadata):
    character, assets = enka_case()
    if metadata == "none":
        assets = None
    elif metadata == "old":
        assets.table("promotions")["relic"] = {"setSkill": {}}
    else:
        assets.table("relic")["61291"] = {}
    before = [(stat.value, stat.raw_value) for stat in character.relics[0].stats]
    attach_enka_roll_counts(character, assets)
    assert all(stat.roll_count is None for stat in character.relics[0].sub_stats)
    assert [(stat.value, stat.raw_value) for stat in character.relics[0].stats] == before
    assert not character.issues


def test_enka_missing_raw_affixes_do_not_infer_counts_from_values():
    character, assets = enka_case()
    character.relics[0].sub_affix_list = []
    attach_enka_roll_counts(character, assets)
    assert all(stat.roll_count is None for stat in character.relics[0].sub_stats)


def test_ambiguous_enka_property_matches_remain_unknown():
    character, assets = enka_case()
    assets.lookup("promotions", "relic")["subAffix"]["5"]["5"]["Property"] = "CriticalDamageBase"
    attach_enka_roll_counts(character, assets)
    assert [stat.roll_count for stat in character.relics[0].sub_stats] == [None, 4, None]


def test_enka_base_alias_match_keeps_existing_stat_type_and_count():
    character, assets = enka_case()
    character.relics[0].sub_stats[0].type = StatType.CRIT_DMG_BASE
    attach_enka_roll_counts(character, assets)
    assert character.relics[0].sub_stats[0].type == StatType.CRIT_DMG_BASE
    assert character.relics[0].sub_stats[0].roll_count == 3
