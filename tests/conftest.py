from __future__ import annotations

import copy
import json
from pathlib import Path
from unittest.mock import AsyncMock
from urllib.parse import urlsplit

import aiohttp
import pytest

from hoyo import AssetStore, Credentials, Hoyo, default_cache

FIXTURES = Path(__file__).parent / "fixtures" / "hsr"


@pytest.fixture(autouse=True)
def no_external_network(monkeypatch):
    default_cache.clear()
    original = aiohttp.ClientSession._request

    async def guarded(session, method, url, **kwargs):
        if urlsplit(str(url)).hostname not in {"localhost", "127.0.0.1"}:
            raise AssertionError("Offline tests attempted external HTTP")
        return await original(session, method, url, **kwargs)

    monkeypatch.setattr(aiohttp.ClientSession, "_request", guarded)


@pytest.fixture
def load_fixture():
    def load(name):
        return json.loads((FIXTURES / (name + ".json")).read_text(encoding="utf-8"))

    return load


@pytest.fixture
def cookies():
    return Credentials(
        ltoken_v2="fixture-general-token", ltuid_v2="fixture-account", game_uid="800000001"
    )


@pytest.fixture
def asset_store(load_fixture):
    data = load_fixture("assets")
    # Native locale captures contain equipped items outside the original Enka
    # showcase subset. Add public item/set labels only; keep golden stat metadata.
    supplement = load_fixture("native_relic_metadata")["tables"]
    for name in ("relic", "relic_set"):
        data["tables"][name].update(supplement[name])
    for language, labels in supplement["text_map"].items():
        data["tables"]["text_map"][language].update(labels)
    return AssetStore.from_tables(data["tables"], version=data["version"])


@pytest.fixture
async def client(cookies, load_fixture, asset_store):
    result = Hoyo.HSR(cookies, env_file=None, asset_store=asset_store)

    async def fixture_response(url, *, endpoint, params, **kwargs):
        if endpoint == "getGameRecordCard":
            return copy.deepcopy(load_fixture("owner_record_card"))
        owner = params["role_id"] == "800000001"
        name = ("owner_" if owner else "public_") + endpoint.replace("/", "_")
        if endpoint in {"challenge", "challenge_story", "challenge_boss"}:
            name += "_" + params["schedule_type"]
        return copy.deepcopy(load_fixture(name))

    result._http.get_json = AsyncMock(side_effect=fixture_response)
    yield result
    await result.close()


@pytest.fixture
async def serve():
    from aiohttp import web

    runners = []

    async def start(handler):
        application = web.Application()
        application.router.add_route("*", "/{tail:.*}", handler)
        runner = web.AppRunner(application)
        await runner.setup()
        site = web.TCPSite(runner, "127.0.0.1", 0)
        await site.start()
        runners.append(runner)
        return f"http://127.0.0.1:{site._server.sockets[0].getsockname()[1]}"

    yield start
    for runner in runners:
        await runner.cleanup()
