import copy
from collections import Counter
from unittest.mock import AsyncMock

import pytest

from hoyo import AssetPolicy, AssetStore, Credentials, Hoyo, Language, PlayerInfo, default_cache
from hoyo.core.http import HttpClient
from hoyo.errors import (
    AssetError,
    CharacterNotFoundError,
    ConfigurationError,
    RateLimitError,
    RecordUnavailableError,
    ResponseValidationError,
    UIDMismatchError,
    VerificationRequiredError,
)
from hoyo.games.hsr.models.profile import EnkaProfile, Info, Profile
from hoyo.games.hsr.parsers.characters import (
    parse_enka_characters,
    parse_enka_profile,
    parse_owner_characters,
    parse_owner_summaries,
)


@pytest.mark.parametrize("method", ["fetch_profile", "fetch_characters"])
async def test_owner_roster_methods_require_explicit_cookies(client, method):
    with pytest.raises(TypeError):
        await getattr(client, method)("800000001")
    with pytest.raises(ConfigurationError):
        await getattr(client, method)("800000001", private_cookies=None)
    client._http.get_json.assert_not_called()


async def test_info_uses_public_basic_identity_and_personal_icons(client):
    original = client._http.get_json.side_effect

    async def response(*args, **kwargs):
        raw = await original(*args, **kwargs)
        if kwargs["endpoint"] == "index":
            raw["data"].update(
                cur_head_icon_url="https://example.invalid/avatar.png",
                phone_background_image_url="https://example.invalid/phone.png",
            )
        elif kwargs["endpoint"] == "role/basicInfo":
            raw["data"]["avatar"] = "https://example.invalid/avatar.png"
        return raw

    client._http.get_json.side_effect = response
    info = await client.fetch_info("800000002")
    assert isinstance(info, Info)
    assert info.profile_icon.endswith("avatar.png")
    assert info.background_image.endswith("phone.png")
    assert info.player.uid == "800000002"
    assert info.player.nickname == "Public Fixture Player"
    assert info.player.level == 70
    assert info.player.region == info.region == "prod_official_asia"
    assert info.player.profile_icon == info.profile_icon
    assert info.player.background_image == info.background_image
    assert all(
        call.kwargs["endpoint"] != "getGameRecordCard"
        for call in client._http.get_json.call_args_list
    )
    basic_call = next(
        call
        for call in client._http.get_json.call_args_list
        if call.kwargs["endpoint"] == "role/basicInfo"
    )
    assert basic_call.kwargs["params"] == {
        "role_id": "800000002",
        "server": "prod_official_asia",
    }
    assert basic_call.kwargs["cookies"] == client._credentials.as_cookies()


@pytest.mark.parametrize("avatar", [None, ""])
async def test_public_basic_info_avatar_falls_back_to_index(client, avatar):
    original = client._http.get_json.side_effect

    async def response(*args, **kwargs):
        raw = await original(*args, **kwargs)
        if kwargs["endpoint"] == "role/basicInfo":
            raw["data"]["avatar"] = avatar
        elif kwargs["endpoint"] == "index":
            raw["data"]["cur_head_icon_url"] = "https://example.invalid/index-avatar.png"
        return raw

    client._http.get_json.side_effect = response
    info = await client.fetch_info("800000002")
    assert (
        info.profile_icon == info.player.profile_icon == "https://example.invalid/index-avatar.png"
    )


@pytest.mark.parametrize(
    "data",
    [
        {},
        {"nickname": "Player", "region": "prod_official_asia", "level": "invalid"},
        {"nickname": "Player", "region": "prod_official_usa", "level": 70},
    ],
)
async def test_malformed_public_basic_info_raises_typed_error(client, data):
    from hoyo.errors import ResponseValidationError

    original = client._http.get_json.side_effect

    async def response(*args, **kwargs):
        raw = await original(*args, **kwargs)
        if kwargs["endpoint"] == "role/basicInfo":
            raw["data"] = data
        return raw

    client._http.get_json.side_effect = response
    with pytest.raises(ResponseValidationError) as error:
        await client.fetch_info("800000002")
    assert error.value.endpoint == "role/basicInfo"


async def test_public_basic_info_access_failure_is_not_an_empty_player(client):
    original = client._http.get_json.side_effect

    async def response(*args, **kwargs):
        raw = await original(*args, **kwargs)
        if kwargs["endpoint"] == "role/basicInfo":
            raw = {"retcode": 10104, "message": "Unavailable", "data": None}
        return raw

    client._http.get_json.side_effect = response
    with pytest.raises(RecordUnavailableError) as error:
        await client.fetch_info("800000002")
    assert error.value.endpoint == "role/basicInfo"


async def test_owner_profile_includes_all_owned_compact_entries(client, cookies, load_fixture):
    profile = await client.fetch_profile(
        "800000001", private_cookies=cookies, asset_policy=AssetPolicy.BEST_EFFORT
    )
    assert isinstance(profile, Profile)
    assert profile.player.nickname == "Fixture Player" and profile.player.level == 70
    assert profile.player.region == "prod_official_asia"
    assert profile.player.region_name == "Asia Server"
    assert profile.profile_icon is None and profile.background_image is None
    assert profile.player.background_image is None
    assert len(profile.characters) == len(load_fixture("owner_index")["data"]["avatar_list"]) == 69
    first = profile.characters[0]
    assert set(first.model_dump()) == {
        "id",
        "icon",
        "rarity",
        "path",
        "element",
        "level",
        "name",
        "light_cone",
    }
    assert set(first.light_cone.model_dump()) == {"name", "rarity", "path", "icon", "level"}
    assert profile.moc.data is not None
    restored = Profile.model_validate_json(profile.model_dump_json())
    assert restored.characters == profile.characters
    card_call = next(
        call
        for call in client._http.get_json.call_args_list
        if call.kwargs["endpoint"] == "getGameRecordCard"
    )
    assert card_call.kwargs["params"] == {"uid": "fixture-account"}
    assert "avatar/info" not in [
        call.kwargs["endpoint"] for call in client._http.get_json.call_args_list
    ]


@pytest.mark.parametrize("equipment", [None, {}, {"id": 0}])
def test_owner_summary_allows_unequipped_cones(load_fixture, asset_store, equipment):
    data = load_fixture("owner_index")["data"]
    data["avatar_list"] = data["avatar_list"][:1]
    data["avatar_list"][0]["equip"] = equipment
    characters, issues = parse_owner_summaries(data, asset_store)
    assert characters[0].light_cone is None and not issues


@pytest.mark.parametrize("equipment", [None, {}, {"tid": 0}])
def test_enka_summary_allows_unequipped_cones(load_fixture, asset_store, equipment):
    data = load_fixture("enka_showcase")
    data["detailInfo"]["avatarDetailList"][0]["equipment"] = equipment
    profile = parse_enka_profile(data, Language.ENGLISH, asset_store)
    assert profile.characters[0].light_cone is None


async def test_owner_single_character_has_identity_and_no_list(client, cookies, load_fixture):
    identifier = load_fixture("owner_avatar_info")["data"]["avatar_list"][0]["id"]
    result = await client.fetch_character("800000001", identifier, private_cookies=cookies)
    assert result.character.id == identifier
    assert result.player.uid == result.uid == "800000001"
    assert result.player.nickname == "Fixture Player"
    assert "characters" not in result.model_dump()
    assert result.character.stats
    with pytest.raises(CharacterNotFoundError) as error:
        await client.fetch_character("800000001", 999999, private_cookies=cookies)
    assert error.value.character_id == 999999 and error.value.provider == "hoyolab"


async def test_owner_character_and_verification_require_explicit_argument(client):
    with pytest.raises(TypeError):
        await client.fetch_character("800000001", 1506)
    with pytest.raises(TypeError):
        await client.verify_cookies("800000001")
    with pytest.raises(ConfigurationError):
        await client.fetch_character("800000001", 1506, private_cookies=None)
    client._http.get_json.assert_not_called()


async def test_owner_verification_returns_shared_player_model(client, cookies):
    result = await client.verify_cookies("800000001", private_cookies=cookies)
    assert result.success and isinstance(result.player, PlayerInfo)
    assert result.player.nickname == "Fixture Player" and result.issue is None
    assert "fixture-general-token" not in result.model_dump_json()
    assert Counter(call.kwargs["endpoint"] for call in client._http.get_json.call_args_list) == {
        "index": 1,
        "getGameRecordCard": 1,
    }


async def test_public_card_does_not_make_invalid_cookies_valid(client, cookies):
    original = client._http.get_json.side_effect

    async def response(*args, **kwargs):
        if kwargs["endpoint"] == "index":
            return {"retcode": 10001, "data": None}
        return await original(*args, **kwargs)

    client._http.get_json.side_effect = response
    result = await client.verify_cookies("800000001", private_cookies=cookies)
    assert not result.success and result.player is None
    assert result.issue.code == "AuthenticationError"


async def test_owner_card_must_match_game_uid_and_region(client, cookies):
    original = client._http.get_json.side_effect

    async def response(*args, **kwargs):
        raw = await original(*args, **kwargs)
        if kwargs["endpoint"] == "getGameRecordCard":
            raw["data"]["list"] = raw["data"]["list"][:-1]
        return raw

    client._http.get_json.side_effect = response
    result = await client.verify_cookies("800000001", private_cookies=cookies)
    assert not result.success and result.issue.code == "UIDMismatchError"
    with pytest.raises(UIDMismatchError):
        await client.fetch_characters("800000001", private_cookies=cookies)


@pytest.mark.parametrize(
    "error", [RateLimitError("Retry later"), VerificationRequiredError("Challenge")]
)
async def test_owner_verification_preserves_operational_failures(client, cookies, error):
    client._http.get_json.side_effect = error
    with pytest.raises(type(error)):
        await client.verify_cookies("800000001", private_cookies=cookies)


async def test_enka_profile_and_verification_do_not_parse_builds(load_fixture, asset_store):
    raw = load_fixture("enka_showcase")
    for character in raw["detailInfo"]["avatarDetailList"]:
        character["relicList"] = "invalid-for-a-detailed-build"
        character["skillTreeList"] = None
    async with Hoyo.EnkaHSR(asset_store=asset_store) as client:
        client._http.get_json = AsyncMock(return_value=raw)
        profile = await client.fetch_profile("800000002")
        assert isinstance(profile, EnkaProfile) and len(profile.characters) == 8
        assert profile.characters[0].name and profile.characters[0].light_cone.path
        assert "stats" not in profile.characters[0].model_dump()
        verification = await client.verify_uid("800000002")
        assert verification.success and verification.player == profile.player
        assert set(verification.model_dump()) == {"success", "player", "issue"}


async def test_enka_single_character_skips_unrelated_builds(load_fixture, asset_store):
    raw = load_fixture("enka_showcase")
    identifier = raw["detailInfo"]["avatarDetailList"][0]["avatarId"]
    raw["detailInfo"]["avatarDetailList"][1]["skillTreeList"] = None
    async with Hoyo.EnkaHSR(asset_store=asset_store) as client:
        client._http.get_json = AsyncMock(return_value=raw)
        result = await client.fetch_character("800000002", str(identifier))
        assert result.character.id == identifier and result.character.stats
        assert result.player.uid == 800000002 and result.ttl == raw["ttl"]
        assert "characters" not in result.model_dump()
        with pytest.raises(CharacterNotFoundError):
            await client.fetch_character("800000002", 999999)


@pytest.mark.parametrize("identifier", [True, 0, -1, "abc", "1.2"])
async def test_invalid_character_ids_fail_before_http(load_fixture, asset_store, identifier):
    async with Hoyo.EnkaHSR(asset_store=asset_store) as client:
        client._http.get_json = AsyncMock(return_value=load_fixture("enka_showcase"))
        with pytest.raises(ConfigurationError):
            await client.fetch_character("800000002", identifier)
        client._http.get_json.assert_not_called()


async def test_uid_verification_false_only_for_invalid_or_missing_uid(asset_store):
    async with Hoyo.EnkaHSR(asset_store=asset_store) as client:
        client._http.get_json = AsyncMock(
            side_effect=RecordUnavailableError("Not found", provider="enka", status=404)
        )
        assert not (await client.verify_uid("800000002")).success
        client._http.get_json.reset_mock()
        assert not (await client.verify_uid("invalid")).success
        client._http.get_json.assert_not_called()
        client._http.get_json.side_effect = RateLimitError("Retry later", provider="enka")
        with pytest.raises(RateLimitError):
            await client.verify_uid("800000002")


async def test_enka_cached_flow_across_client_contexts(load_fixture, asset_store, monkeypatch):
    raw = load_fixture("enka_showcase")
    identifier = raw["detailInfo"]["avatarDetailList"][0]["avatarId"]
    request = AsyncMock(return_value=raw)
    monkeypatch.setattr(HttpClient, "_request", request)
    async with Hoyo.EnkaHSR(asset_store=asset_store) as client:
        profile = await client.fetch_profile("800000002")
        profile.characters[0].name = "Local mutation"
        assert client._http.cache is default_cache
    async with Hoyo.EnkaHSR(asset_store=asset_store) as client:
        single = await client.fetch_character("800000002", identifier)
        all_characters = await client.fetch_characters("800000002")
        assert single.character == all_characters.characters[0]
        assert single.character.name != "Local mutation"
        assert (await client.verify_uid("800000002")).success
    assert request.await_count == 1


async def test_owner_cached_flow_and_cookie_isolation(
    cookies, load_fixture, asset_store, monkeypatch
):
    counts = Counter()

    async def request(url, provider, endpoint, params, headers, supplied_cookies):
        counts[endpoint] += 1
        if endpoint == "getGameRecordCard":
            return copy.deepcopy(load_fixture("owner_record_card"))
        name = "owner_" + endpoint.replace("/", "_")
        if endpoint in {"challenge", "challenge_story", "challenge_boss"}:
            name += "_" + params["schedule_type"]
        return copy.deepcopy(load_fixture(name))

    monkeypatch.setattr(HttpClient, "_request", AsyncMock(side_effect=request))
    async with Hoyo.HSR(cookies, env_file=None, asset_store=asset_store) as client:
        profile = await client.fetch_profile(
            "800000001", private_cookies=cookies, asset_policy=AssetPolicy.BEST_EFFORT
        )
    async with Hoyo.HSR(cookies, env_file=None, asset_store=asset_store) as client:
        single = await client.fetch_character(
            "800000001", profile.characters[0].id, private_cookies=cookies
        )
        all_characters = await client.fetch_characters("800000001", private_cookies=cookies)
        assert single.character == all_characters.characters[0]
        assert (await client.verify_cookies("800000001", private_cookies=cookies)).success
        assert counts["getGameRecordCard"] == counts["index"] == counts["avatar/info"] == 1
        assert counts["role/basicInfo"] == 1
        other = Credentials(
            ltoken_v2="other-owner-token", ltuid_v2="fixture-account", game_uid="800000001"
        )
        assert (await client.verify_cookies("800000001", private_cookies=other)).success
        assert counts["getGameRecordCard"] == counts["index"] == 2


def test_removed_methods_and_lowercase_long_names():
    assert not hasattr(Hoyo.HSR, "fetch_showcase") and not hasattr(Hoyo.EnkaHSR, "fetch_showcase")
    assert all(not hasattr(Hoyo.HSR, name) for name in ["fetch_MOC", "fetch_PF", "fetch_CW"])
    assert Hoyo.HSR.fetch_memory_of_chaos is Hoyo.HSR.fetch_moc
    assert Hoyo.HSR.fetch_pure_fiction is Hoyo.HSR.fetch_pf
    assert Hoyo.HSR.fetch_currency_war is Hoyo.HSR.fetch_cw


@pytest.mark.parametrize("language", list(Language))
def test_summary_names_match_localized_detailed_models(load_fixture, asset_store, language):
    raw = load_fixture("enka_showcase")
    summary = parse_enka_profile(raw, language, asset_store)
    detailed = parse_enka_characters(raw, language, asset_store)
    assert summary.player == detailed.player
    assert [(entry.id, entry.name) for entry in summary.characters] == [
        (entry.id, entry.name) for entry in detailed.characters
    ]
    assert [entry.light_cone.name for entry in summary.characters if entry.light_cone] == [
        entry.light_cone.name for entry in detailed.characters if entry.light_cone
    ]


def test_native_single_skips_other_invalid_builds_and_keeps_cone_path(load_fixture, asset_store):
    raw = load_fixture("owner_avatar_info")["data"]
    identifier = raw["avatar_list"][0]["id"]
    raw["avatar_list"][1]["properties"] = None
    selected = parse_owner_characters(
        raw, "800000001", Language.ENGLISH, assets=asset_store, character_id=identifier
    )
    assert len(selected.characters) == 1
    assert selected.characters[0].light_cone.path.value == "Elation"
    selected_raw = copy.deepcopy(raw)
    selected_raw["avatar_list"][0]["equip"] = None
    unequipped = parse_owner_characters(
        selected_raw, "800000001", Language.ENGLISH, character_id=identifier
    )
    assert unequipped.characters[0].light_cone is None


async def test_verification_schema_errors_are_not_false_results(client, cookies):
    from hoyo.errors import ResponseValidationError

    original = client._http.get_json.side_effect

    async def response(*args, **kwargs):
        raw = await original(*args, **kwargs)
        if kwargs["endpoint"] == "index":
            raw["data"]["stats"] = {}
        return raw

    client._http.get_json.side_effect = response
    with pytest.raises(ResponseValidationError) as error:
        await client.verify_cookies("800000001", private_cookies=cookies)
    assert error.value.endpoint == "index"


async def test_empty_owner_profile_needs_no_asset_download(client, cookies, monkeypatch):
    original = client._http.get_json.side_effect
    ensure = AsyncMock(side_effect=AssertionError("Empty roster attempted metadata download"))
    monkeypatch.setattr(client.assets, "ensure", ensure)

    async def response(*args, **kwargs):
        raw = await original(*args, **kwargs)
        if kwargs["endpoint"] == "index":
            raw["data"]["avatar_list"] = []
        return raw

    client._http.get_json.side_effect = response
    profile = await client.fetch_profile("800000001", private_cookies=cookies)
    assert profile.characters == []
    ensure.assert_not_called()


@pytest.mark.parametrize("method", ["fetch_character", "fetch_characters"])
async def test_detailed_owner_methods_load_cone_metadata(client, cookies, load_fixture, method):
    client.assets.ensure = AsyncMock(wraps=client.assets.ensure)
    arguments = ["800000001"]
    if method == "fetch_character":
        arguments.append(load_fixture("owner_avatar_info")["data"]["avatar_list"][0]["id"])
    result = await getattr(client, method)(*arguments, private_cookies=cookies)
    client.assets.ensure.assert_awaited_once_with(client._http)
    character = result.character if method == "fetch_character" else result.characters[0]
    assert character.light_cone.stats_available and len(character.light_cone.stats) == 3


@pytest.mark.parametrize("method", ["fetch_character", "fetch_characters"])
async def test_relic_equipped_owner_builds_load_assets_without_a_cone(
    client, cookies, load_fixture, method
):
    original = client._http.get_json.side_effect

    async def response(*args, **kwargs):
        raw = await original(*args, **kwargs)
        if kwargs["endpoint"] == "avatar/info":
            entries = raw["data"]["avatar_list"]
            for entry in entries[:1] if method == "fetch_character" else entries:
                entry["equip"] = None
        return raw

    client._http.get_json.side_effect = response
    client.assets.ensure = AsyncMock(wraps=client.assets.ensure)
    arguments = ["800000001"]
    if method == "fetch_character":
        arguments.append(load_fixture("owner_avatar_info")["data"]["avatar_list"][0]["id"])
    result = await getattr(client, method)(*arguments, private_cookies=cookies)
    client.assets.ensure.assert_awaited_once_with(client._http)
    character = result.character if method == "fetch_character" else result.characters[0]
    assert character.light_cone is None
    assert character.relics and character.equipped_relic_sets


@pytest.mark.parametrize("method", ["fetch_character", "fetch_characters"])
async def test_fully_unequipped_owner_builds_do_not_load_assets(
    client, cookies, load_fixture, method
):
    original = client._http.get_json.side_effect

    async def response(*args, **kwargs):
        raw = await original(*args, **kwargs)
        if kwargs["endpoint"] == "avatar/info":
            entries = raw["data"]["avatar_list"]
            for entry in entries[:1] if method == "fetch_character" else entries:
                entry["equip"] = None
                entry["relics"] = []
                entry["ornaments"] = []
        return raw

    client._http.get_json.side_effect = response
    client.assets.ensure = AsyncMock(side_effect=AssertionError("Unexpected metadata load"))
    arguments = ["800000001"]
    if method == "fetch_character":
        arguments.append(load_fixture("owner_avatar_info")["data"]["avatar_list"][0]["id"])
    result = await getattr(client, method)(*arguments, private_cookies=cookies)
    client.assets.ensure.assert_not_called()
    character = result.character if method == "fetch_character" else result.characters[0]
    assert character.light_cone is None and not character.relics
    assert character.equipped_relic_sets == []


@pytest.mark.parametrize("policy", [AssetPolicy.STRICT, AssetPolicy.BEST_EFFORT])
@pytest.mark.parametrize("method", ["fetch_character", "fetch_characters"])
async def test_unequipped_boundary_loads_metadata_and_resolves_phase(
    client, cookies, method, policy
):
    original = client._http.get_json.side_effect

    async def response(*args, **kwargs):
        raw = await original(*args, **kwargs)
        if kwargs["endpoint"] == "avatar/info":
            entries = raw["data"]["avatar_list"]
            for entry in entries:
                entry["equip"] = None
                entry["relics"] = []
                entry["ornaments"] = []
            entries[0]["level"] = 60
            properties = {item["property_type"]: item for item in entries[0]["properties"]}
            for identifier, value in ((1, "848"), (2, "314"), (3, "530")):
                properties[identifier]["base"] = value
        return raw

    client._http.get_json.side_effect = response
    client.assets.ensure = AsyncMock(wraps=client.assets.ensure)
    arguments = ["800000001", 1506] if method == "fetch_character" else ["800000001"]
    result = await getattr(client, method)(*arguments, private_cookies=cookies, asset_policy=policy)
    client.assets.ensure.assert_awaited_once_with(client._http)
    character = result.character if method == "fetch_character" else result.characters[0]
    assert character.light_cone is None
    assert character.ascension == 5 and character.max_level == 70
    assert "ascension" not in character.missing_fields


async def test_single_character_ignores_other_boundary_metadata(client, cookies):
    original = client._http.get_json.side_effect

    async def response(*args, **kwargs):
        raw = await original(*args, **kwargs)
        if kwargs["endpoint"] == "avatar/info":
            entries = raw["data"]["avatar_list"]
            entries[0]["equip"] = None
            entries[0]["relics"] = []
            entries[0]["ornaments"] = []
            entries[1]["level"] = 60
        return raw

    client._http.get_json.side_effect = response
    client.assets.ensure = AsyncMock(side_effect=AssertionError("Unexpected metadata load"))
    result = await client.fetch_character("800000001", 1506, private_cookies=cookies)
    client.assets.ensure.assert_not_called()
    assert result.character.ascension == 6 and result.character.light_cone is None


@pytest.mark.parametrize("policy", [AssetPolicy.STRICT, AssetPolicy.BEST_EFFORT])
async def test_owner_cone_asset_failure_respects_policy(client, cookies, monkeypatch, policy):
    store = AssetStore()
    monkeypatch.setattr(store, "ensure", AsyncMock(side_effect=AssetError("Fixture unavailable")))
    client.assets = store
    if policy == AssetPolicy.STRICT:
        with pytest.raises(AssetError, match="Fixture unavailable"):
            await client.fetch_characters("800000001", private_cookies=cookies, asset_policy=policy)
    else:
        result = await client.fetch_characters(
            "800000001", private_cookies=cookies, asset_policy=policy
        )
        assert result.characters[0].light_cone.stats == []
        assert not result.characters[0].light_cone.stats_available
        assert any(issue.code == "AssetError" for issue in result.meta.issues)


@pytest.mark.parametrize("method", ["fetch_character", "fetch_characters"])
async def test_malformed_owner_roster_is_not_a_missing_character(client, cookies, method):
    original = client._http.get_json.side_effect

    async def response(*args, **kwargs):
        raw = await original(*args, **kwargs)
        if kwargs["endpoint"] == "avatar/info":
            raw["data"].pop("avatar_list")
        return raw

    client._http.get_json.side_effect = response
    client.assets.ensure = AsyncMock(side_effect=AssertionError("Unexpected metadata load"))
    arguments = ["800000001", 1506] if method == "fetch_character" else ["800000001"]
    with pytest.raises(ResponseValidationError) as error:
        await getattr(client, method)(*arguments, private_cookies=cookies)
    assert error.value.endpoint == "avatar/info"
    client.assets.ensure.assert_not_called()
