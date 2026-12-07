import asyncio

import pytest

from hoyo import Credentials, Schedule
from hoyo.errors import (
    AuthenticationError,
    ConfigurationError,
    MissingCredentialsError,
    RecordUnavailableError,
    UIDMismatchError,
)


@pytest.mark.parametrize(
    "method", ["fetch_notes", "fetch_showcase", "fetch_achievements", "fetch_exploration"]
)
async def test_owner_method_requires_explicit_cookies(client, method):
    with pytest.raises(TypeError):
        await getattr(client, method)("800000001")
    with pytest.raises(MissingCredentialsError):
        await getattr(client, method)("800000001", private_cookies=None)
    client._http.get_json.assert_not_called()


async def test_owner_uid_assertion(client, cookies):
    with pytest.raises(UIDMismatchError):
        await client.fetch_notes("800000002", private_cookies=cookies)
    client._http.get_json.assert_not_called()


@pytest.mark.parametrize(
    "method", ["fetch_notes", "fetch_showcase", "fetch_achievements", "fetch_exploration"]
)
async def test_owner_fixture_methods(client, cookies, method):
    result = await getattr(client, method)("800000001", private_cookies=cookies)
    assert result.meta.provider == "hoyolab"
    assert result.meta.language.value == "en"
    assert "fixture-general-token" not in result.model_dump_json()


@pytest.mark.parametrize("method", ["fetch_moc", "fetch_pf", "fetch_shadow"])
@pytest.mark.parametrize("schedule", list(Schedule))
async def test_public_periods_and_full_details(client, method, schedule):
    record = await getattr(client, method)("800000002", schedule=schedule, need_all=True)
    assert record.schedule == schedule
    assert record.floors
    params = client._http.get_json.call_args.kwargs["params"]
    assert params["role_id"] == "800000002" and params["need_all"] == "true"


async def test_endgame_schedules_exclude_event_activities(client):
    events, endgames, banners = await asyncio.gather(
        client.fetch_events(), client.fetch_endgames(), client.fetch_banners()
    )
    assert events.events and endgames.schedules and banners.characters
    assert all(hasattr(item, "mode") for item in endgames.schedules)
    assert all(hasattr(item, "type") for item in events.events)
    assert all(item.time.starts_at > endgames.server_time for item in endgames.upcoming)
    assert all(
        item.time.starts_at <= endgames.server_time < item.time.ends_at
        for item in endgames.available
    )


async def test_general_override_requires_account_and_uid(client):
    with pytest.raises(ConfigurationError):
        await client.fetch_calendar(uid="800000002")
    with pytest.raises(ConfigurationError):
        await client.fetch_calendar(
            private_cookies=Credentials(ltoken_v2="private-token", ltuid_v2="private-id")
        )


async def test_public_cookie_override_may_target_another_player(client, cookies):
    await client.fetch_moc("800000002", private_cookies=cookies)
    assert client._http.get_json.call_args.kwargs["cookies"] == cookies.as_cookies()


async def test_profile_is_concise_and_period_specific(client):
    profile = await client.fetch_profile("800000002", schedule=Schedule.PREVIOUS)
    assert profile.role.uid == "800000002"
    assert profile.moc.status == "available"
    assert profile.moc.data.schedule == Schedule.PREVIOUS
    assert "floors" not in profile.moc.data.model_dump()
    assert "all_floor_detail" not in profile.model_dump_json()
    assert profile.currency_wars.data.division.name


async def test_profile_partial_and_strict(client, monkeypatch):
    async def denied(*args, **kwargs):
        raise RecordUnavailableError("Unavailable", endpoint="challenge", retcode=10104)

    monkeypatch.setattr(client, "fetch_moc", denied)
    profile = await client.fetch_profile("800000002")
    assert profile.moc.status == "unavailable" and profile.moc.data is None
    assert profile.pure_fiction.status == "available"
    with pytest.raises(RecordUnavailableError):
        await client.fetch_profile("800000002", strict=True)


async def test_profile_auth_failure_is_never_partial(client, monkeypatch):
    async def invalid(*args, **kwargs):
        raise AuthenticationError("Authentication failed")

    monkeypatch.setattr(client, "fetch_moc", invalid)
    with pytest.raises(AuthenticationError):
        await client.fetch_profile("800000002")


async def test_malformed_profile_overview_raises_typed_schema_error(client):
    from hoyo.errors import ResponseValidationError

    client._http.get_json.return_value = {"retcode": 0, "data": {"stats": {}}}
    client._http.get_json.side_effect = None
    with pytest.raises(ResponseValidationError) as error:
        await client.fetch_profile("800000002")
    assert error.value.endpoint == "index"


async def test_http_200_retcode_is_checked(client, cookies):
    with pytest.raises(RecordUnavailableError) as error:
        await client.fetch_notes(
            "800000002", private_cookies=cookies.model_copy(update={"game_uid": None})
        )
    assert error.value.retcode == 10104
