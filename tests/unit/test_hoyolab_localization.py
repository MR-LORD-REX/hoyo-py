"""Localized metadata names retain native observations and never fall back to English."""

from __future__ import annotations

import copy

import pytest

from hoyo import AssetPolicy, AssetStore, Language, StatType
from hoyo.games.hsr.parsers.characters import _stat, parse_owner_characters
from hoyo.games.hsr.parsers.localization import localized_item_name, localized_label


@pytest.mark.parametrize("language", list(Language))
def test_native_names_and_used_stat_labels_resolve_in_each_locale(
    load_fixture, asset_store, language
):
    raw = load_fixture("localized_" + language.value)["data"]
    original = copy.deepcopy(raw)
    result = parse_owner_characters(raw, "800000001", language, assets=asset_store)
    text = asset_store.lookup("text_map", language.value)
    source_by_id = {entry["id"]: entry for entry in raw["avatar_list"]}
    label_checks = differences = 0

    for character in result.characters:
        source = source_by_id[character.id]
        metadata = asset_store.table("characters").get(str(character.id))
        # Cyrene is absent from the old core fixture; its native name is retained.
        expected_name = text[str(metadata["AvatarName"]["Hash"])] if metadata else source["name"]
        assert character.name == expected_name == source["name"]
        assert character.native_name is None

        cone = character.light_cone
        assert cone is not None
        cone_metadata = asset_store.lookup("light_cone", cone.id)
        expected_cone_name = text.get(
            str(cone_metadata["EquipmentName"]["Hash"]), source["equip"]["name"]
        )
        assert cone.name == expected_cone_name == source["equip"]["name"]
        assert cone.native_name is None

        stats = list(character.stats.values()) + cone.stats
        stats.extend(stat for relic in character.relics for stat in relic.stats)
        for stat in stats:
            native_label = raw["property_info"][str(stat.property_id)]["name"]
            assert stat.name == text[str(stat.type)]
            assert stat.native_name == (native_label if stat.name != native_label else None)
            assert stat.property_id is not None
            label_checks += 1
            differences += stat.name != native_label

    # These three-character fixtures cover 1,794 actual labels across 13 locales.
    # Russian uses Cyrillic НР natively and Latin HP in the metadata.
    assert label_checks == 138
    assert differences == (18 if language == Language.RUSSIAN else 0)
    assert raw == original


def test_russian_base_hp_retains_native_label_and_display(load_fixture, asset_store):
    raw = load_fixture("localized_ru")["data"]
    result = parse_owner_characters(raw, "800000001", Language.RUSSIAN, assets=asset_store)
    character = result.characters[0]
    hp = character.stats[StatType.MAX_HP]
    cone_hp = next(stat for stat in character.light_cone.stats if stat.type == StatType.BASE_HP)

    assert hp.name == "HP" and hp.native_name == "НР"
    assert cone_hp.name == "Базовое HP" and cone_hp.native_name == "Базовое НР"
    assert hp.raw_value == raw["avatar_list"][0]["properties"][0]["final"]
    restored = type(result).model_validate_json(result.model_dump_json())
    assert restored.characters[0].stats[StatType.MAX_HP].native_name == "НР"
    assert restored.characters[0].light_cone.stats[0].native_name == "Базовое НР"


@pytest.mark.parametrize(
    "tables",
    [
        {},
        {"text_map": {"en": {"CriticalChance": "English CRIT Rate"}}},
        {"text_map": {"ja": {}, "en": {"CriticalChance": "English CRIT Rate"}}},
    ],
)
def test_missing_language_or_key_preserves_native_label_without_english_fallback(tables):
    assets = AssetStore.from_tables(tables)
    source = {"property_type": 52, "value": "6.4%", "times": 2}
    descriptors = {"52": {"name": "会心率", "icon": ""}}
    stat = _stat(
        source,
        descriptors,
        AssetPolicy.STRICT,
        substat=True,
        assets=assets,
        language=Language.JAPANESE,
    )

    assert stat.name == "会心率"
    assert stat.native_name is None
    assert stat.type == StatType.CRIT_RATE  # H1 identity does not depend on a label lookup.
    assert stat.property_id == 52 and stat.roll_count == 2
    assert stat.value == pytest.approx(0.064)


@pytest.mark.parametrize("metadata_label", [None, "", 123, "#1[f1]%", "<unbreak>HP</unbreak>"])
def test_empty_or_template_metadata_is_not_used_as_a_plain_label(metadata_label):
    assets = AssetStore.from_tables({"text_map": {"en": {"HealTakenRatio": metadata_label}}})

    assert (
        localized_label(assets, Language.ENGLISH, "HealTakenRatio", "Incoming Healing")
        == "Incoming Healing"
    )
    stat = _stat(
        {"property_type": 36, "final": "10%"},
        {"36": {"name": "Incoming Healing"}},
        AssetPolicy.STRICT,
        assets=assets,
    )
    assert stat.name == "Incoming Healing"
    assert stat.native_name is None and stat.type == StatType.INCOMING_HEALING_BOOST


def test_no_assets_keeps_native_name_and_canonical_substat_type():
    stat = _stat(
        {"property_type": 53, "value": "12.9%", "times": 2},
        {"53": {"name": "会心ダメージ"}},
        AssetPolicy.STRICT,
        substat=True,
        language=Language.JAPANESE,
    )

    assert stat.type == StatType.CRIT_DMG
    assert stat.name == "会心ダメージ" and stat.native_name is None
    assert (
        localized_item_name(None, Language.JAPANESE, "characters", 1506, "AvatarName", "銀狼")
        == "銀狼"
    )


@pytest.mark.parametrize(
    "text_map",
    [
        {"en": {"1506-name": "English Silver Wolf"}},
        {"ja": {}, "en": {"1506-name": "English Silver Wolf"}},
        {"ja": {"1506-name": "<b>銀狼</b>"}},
    ],
)
def test_item_name_lookup_stays_in_requested_language_and_rejects_markup(text_map):
    assets = AssetStore.from_tables(
        {"characters": {"1506": {"AvatarName": {"Hash": "1506-name"}}}, "text_map": text_map}
    )

    assert (
        localized_item_name(assets, Language.JAPANESE, "characters", 1506, "AvatarName", "銀狼")
        == "銀狼"
    )


def test_trailblazer_metadata_alias_preserves_native_name_and_character_id():
    assets = AssetStore.from_tables(
        {
            "characters": {"8009": {"AvatarName": {"Hash": "8009-name"}}},
            "text_map": {"en": {"8009-name": "Caelus", "MaxHP": "HP"}},
        }
    )
    source = {
        "avatar_list": [
            {
                "id": 8009,
                "name": "Trailblazer",
                "level": 80,
                "rank": 0,
                "rarity": 5,
                "element": "physical",
                "base_type": 9,
                "properties": [{"property_type": 1, "base": "100", "add": "0", "final": "100"}],
                "skills": [{"point_id": "8009001", "point_type": 2, "level": 1}],
            }
        ],
        "property_info": {"1": {"name": "HP"}},
    }
    original = copy.deepcopy(source)
    result = parse_owner_characters(source, "800000001", Language.ENGLISH, assets=assets)
    character = result.characters[0]

    assert character.id == 8009
    assert character.name == "Caelus" and character.native_name == "Trailblazer"
    assert character.stats[StatType.MAX_HP].value == 100
    assert source == original
    restored = type(result).model_validate_json(result.model_dump_json())
    assert restored.characters[0].native_name == "Trailblazer"


def test_changed_native_cone_title_is_preserved_when_metadata_name_is_used(
    load_fixture, asset_store
):
    source = load_fixture("localized_en")["data"]
    source["avatar_list"] = source["avatar_list"][:1]
    source["avatar_list"][0]["equip"]["name"] = "Native cone title"
    result = parse_owner_characters(source, "800000001", Language.ENGLISH, assets=asset_store)
    cone = result.characters[0].light_cone
    metadata = asset_store.lookup("light_cone", cone.id)
    expected = asset_store.lookup("text_map", "en")[str(metadata["EquipmentName"]["Hash"])]

    assert cone.name == expected
    assert cone.native_name == "Native cone title"
