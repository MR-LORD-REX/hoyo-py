import copy
import json
from unittest.mock import AsyncMock

import pytest

from hoyo import AssetStore, Language
from hoyo.core.http import HttpClient
from hoyo.errors import AssetUpdateError
from hoyo.games.hsr.assets.store import SOURCES, _digest
from hoyo.games.hsr.parsers.characters import parse_enka_characters


@pytest.fixture
def modern_sources(load_fixture):
    sources = load_fixture("official_asset_sources")["sources"]
    supplements = load_fixture("assets")["tables"]
    sources.update({name: supplements[name] for name in SOURCES if name not in sources})
    return sources


def mock_sources(transport, sources):
    async def response(url, *, endpoint, **kwargs):
        if endpoint == "revision":
            return {"sha": "a" * 40}
        assert "/" + "a" * 40 + "/" in url
        return copy.deepcopy(sources[endpoint])

    transport.get_json = AsyncMock(side_effect=response)


async def test_modern_official_sources_preserve_statistics_and_metadata(
    tmp_path, modern_sources, load_fixture
):
    transport = HttpClient(max_retries=0)
    mock_sources(transport, modern_sources)
    store = AssetStore(tmp_path)
    try:
        update = await store.update(transport)
        assert update.files == 11
        package = json.loads((tmp_path / "snapshot.json").read_text(encoding="utf-8"))
        assert package["schema_version"] == 2
        assert package["normalization_version"] == 1
        assert set(package["tables"]) == set(SOURCES)
        assert set(update.revisions) == {"EnkaNetwork/API-docs", "seriaati/enka-py-assets"}
        assert package["sources"]["_tree"]["path"] == "store/hsr/tree.json"
        assert package["sources"]["characters"]["path"] == "store/hsr/avatars.json"
        assert all("honker_" not in call.args[0] for call in transport.get_json.call_args_list)
        assert (
            sum(call.kwargs["endpoint"] != "revision" for call in transport.get_json.call_args_list)
            == 12
        )
        assert store.lookup("characters", 1506)["AvatarName"]["Hash"] == "11557317042334401025"
        assert store.lookup("characters", 1510)["AvatarName"]["Hash"] == "12653203655511224443"
        kafka = store.lookup("characters", 1005)
        assert kafka["SkillTree"]["0"]["AvatarSkills"][0] == 1005001
        assert kafka["SkillTree"]["1"]["AvatarSkills"][0] == 11005001
        assert "Skins" in kafka
        assert store.lookup("promotions", "equipment")["23057"]["6"]["HPAdd"] == 7.92
        assert store.lookup("promotions", "relic")["subAffix"]["5"]["9"]["StepValue"] == 0.00648
        assert store.lookup("relic", 61291)["Icon"].startswith("SpriteOutput/")
        assert store.lookup("relic", 61291)["SetID"] == 129

        parsed = parse_enka_characters(load_fixture("enka_showcase"), Language.ENGLISH, store)
        baseline = load_fixture("expected_enka_stats")["stats"]
        assert len(parsed.characters) == 8
        for character in parsed.characters:
            assert {
                str(kind): stat.value for kind, stat in character.stats.items()
            } == pytest.approx(baseline[str(character.id)])
        assert parsed.characters[0].light_cone.stats[0].value == pytest.approx(1164.24)
    finally:
        await transport.close()


@pytest.mark.parametrize(
    "endpoint,key,value",
    [
        ("characters", "1506", {"Promotion": []}),
        ("light_cone", "23057", {"Promotion": {"6": {"BaseHP": 1}}}),
        ("relic", "Items", None),
        ("relic", "Sets", []),
        ("promotions", "SubAffix", None),
    ],
)
async def test_malformed_modern_sources_preserve_committed_snapshot(
    tmp_path, modern_sources, endpoint, key, value
):
    transport = HttpClient(max_retries=0)
    mock_sources(transport, modern_sources)
    store = AssetStore(tmp_path)
    try:
        await store.update(transport)
        before = (tmp_path / "snapshot.json").read_bytes()
        version = store.version
        previous_character = copy.deepcopy(store.lookup("characters", 1506))
        modern_sources[endpoint][key] = value
        with pytest.raises(AssetUpdateError):
            await store.update(transport)
        assert (tmp_path / "snapshot.json").read_bytes() == before
        assert store.version == version
        assert store.lookup("characters", 1506) == previous_character
    finally:
        await transport.close()


@pytest.mark.parametrize(
    "path,invalid",
    [
        (path, invalid)
        for path, nonnegative in [
            (("characters", "1506", "Promotion", "6", "HPBase"), True),
            (("light_cone", "23057", "Promotion", "6", "BaseHPAdd"), True),
            (("promotions", "MainAffix", "51", "1", "BaseValue"), True),
            (("promotions", "MainAffix", "51", "1", "LevelAdd"), True),
            (("promotions", "SubAffix", "5", "7", "BaseValue"), True),
            (("promotions", "SubAffix", "5", "7", "StepValue"), True),
            (("light_cone", "23057", "EquipmentSkill", "1", "props", "FutureProperty"), False),
            (("relic", "Sets", "129", "SetSkills", "2", "props", "CriticalDamageBase"), False),
            (("_tree", "1506202", "1", "props", "SpeedDelta"), False),
        ]
        for invalid in ["1.5", True, None, float("inf"), float("nan"), -1]
        if nonnegative or invalid != -1
    ],
)
async def test_invalid_numeric_metadata_cannot_replace_valid_snapshot(
    tmp_path, modern_sources, path, invalid
):
    transport = HttpClient(max_retries=0)
    mock_sources(transport, modern_sources)
    store = AssetStore(tmp_path)
    try:
        await store.update(transport)
        snapshot = tmp_path / "snapshot.json"
        before = snapshot.read_bytes()
        version = store.version
        node = modern_sources
        for key in path[:-1]:
            node = node[key]
        node[path[-1]] = invalid
        with pytest.raises(AssetUpdateError):
            await store.update(transport)
        assert snapshot.read_bytes() == before
        assert store.version == version
        assert store.lookup("characters", 1506)["AvatarName"]["Hash"] == "11557317042334401025"
    finally:
        await transport.close()


async def test_finite_unknown_properties_and_new_ids_are_preserved(tmp_path, modern_sources):
    future = copy.deepcopy(modern_sources["characters"]["1506"])
    future["FutureField"] = {"opaque": "retained"}
    future["Promotion"]["6"]["FutureField"] = "not a known numeric coefficient"
    modern_sources["characters"]["999999"] = future
    modern_sources["light_cone"]["23057"]["EquipmentSkill"]["1"]["props"]["FutureProperty"] = -0.25
    modern_sources["promotions"]["SubAffix"]["5"]["FutureAffix"] = {
        "Property": "FutureProperty",
        "BaseValue": 0,
        "StepValue": 0.3,
        "FutureField": "retained",
    }
    transport = HttpClient(max_retries=0)
    mock_sources(transport, modern_sources)
    try:
        store = AssetStore(tmp_path)
        await store.update(transport)
        assert store.lookup("characters", "999999")["FutureField"] == {"opaque": "retained"}
        assert (
            store.lookup("promotions", "equipmentSkill")["23057"]["1"]["props"]["FutureProperty"]
            == -0.25
        )
        assert store.lookup("promotions", "relic")["subAffix"]["5"]["FutureAffix"]["BaseValue"] == 0
    finally:
        await transport.close()


async def test_schema_one_snapshot_is_loaded_without_migration_or_network(tmp_path, load_fixture):
    tables = load_fixture("assets")["tables"]
    package = {
        "schema_version": 1,
        "version": "legacy-installed-snapshot",
        "tables": tables,
        "checksums": {name: _digest(table) for name, table in tables.items()},
    }
    snapshot = tmp_path / "snapshot.json"
    snapshot.write_text(json.dumps(package), encoding="utf-8")
    before = snapshot.read_bytes()
    transport = HttpClient()
    transport.get_json = AsyncMock(side_effect=AssertionError("Legacy cache attempted download"))
    try:
        store = AssetStore(tmp_path)
        await store.ensure(transport)
        assert store.version == "legacy-installed-snapshot"
        assert store.table("characters") == tables["characters"]
        assert snapshot.read_bytes() == before
        transport.get_json.assert_not_awaited()
    finally:
        await transport.close()


def test_existing_eleven_file_directory_keeps_normalized_schema(tmp_path, load_fixture):
    tables = load_fixture("assets")["tables"]
    for name, table in tables.items():
        (tmp_path / (name + ".json")).write_text(json.dumps(table), encoding="utf-8")
    store = AssetStore.from_directory(tmp_path)
    assert {name: store.table(name) for name in SOURCES} == tables


async def test_unsupported_normalization_does_not_accept_new_snapshot(tmp_path, modern_sources):
    from hoyo.errors import AssetError

    transport = HttpClient(max_retries=0)
    mock_sources(transport, modern_sources)
    try:
        await AssetStore(tmp_path).update(transport)
        snapshot = tmp_path / "snapshot.json"
        package = json.loads(snapshot.read_text(encoding="utf-8"))
        package["normalization_version"] = 999
        snapshot.write_text(json.dumps(package), encoding="utf-8")
        transport.get_json.reset_mock()
        with pytest.raises(AssetError):
            await AssetStore(tmp_path).ensure(transport)
        transport.get_json.assert_not_awaited()
    finally:
        await transport.close()
