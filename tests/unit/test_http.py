import asyncio
import logging

import aiohttp
import pytest
from aiohttp import web

from hoyo.core.cache import MemoryCache, NullCache, default_cache
from hoyo.core.http import HttpClient
from hoyo.errors import (
    ConfigurationError,
    RateLimitError,
    RequestTimeoutError,
    ResponseValidationError,
    TransportError,
)


async def test_scoped_cache_and_concurrent_identity_isolation(serve):
    calls = []

    async def handler(request):
        calls.append(dict(request.cookies))
        await asyncio.sleep(0.01)
        return web.json_response({"marker": request.cookies.get("ltoken_v2"), "nested": [1]})

    url = await serve(handler)
    client = HttpClient(max_retries=0)
    try:

        async def get(identity):
            return await client.get_json(
                url,
                provider="hoyolab",
                endpoint="fixture",
                identity=identity,
                cookies={"ltoken_v2": identity},
                ttl=60,
            )

        first, second, repeated = await asyncio.gather(get("first"), get("second"), get("first"))
        assert first["marker"] == repeated["marker"] == "first"
        assert second["marker"] == "second" and len(calls) == 2
        first["nested"].append(2)
        assert (await get("first"))["nested"] == [1]
        assert not list(client.session().cookie_jar)
    finally:
        await client.close()


async def test_retry_transient_then_success(serve):
    calls = 0

    async def handler(request):
        nonlocal calls
        calls += 1
        return (
            web.Response(status=503, headers={"Retry-After": "0"})
            if calls == 1
            else web.json_response({"ok": True})
        )

    client = HttpClient(max_retries=1)
    try:
        response = await client.get_json(
            await serve(handler), provider="hoyolab", endpoint="fixture"
        )
        assert response["ok"] and calls == 2
    finally:
        await client.close()


async def test_cancelling_one_waiter_keeps_shared_request_alive(serve):
    import asyncio

    entered, release = asyncio.Event(), asyncio.Event()
    calls = 0

    async def handler(request):
        nonlocal calls
        calls += 1
        entered.set()
        await release.wait()
        return web.json_response({"ok": True})

    url = await serve(handler)
    client = HttpClient(max_retries=0)
    first = asyncio.create_task(client.get_json(url, provider="enka", endpoint="fixture"))
    try:
        await asyncio.wait_for(entered.wait(), 2)
        second = asyncio.create_task(client.get_json(url, provider="enka", endpoint="fixture"))
        await asyncio.sleep(0)
        first.cancel()
        with pytest.raises(asyncio.CancelledError):
            await first
        release.set()
        assert await asyncio.wait_for(second, 2) == {"ok": True}
        assert calls == 1
    finally:
        release.set()
        await client.close()


async def test_long_retry_after_is_not_ignored(serve):
    async def handler(request):
        return web.Response(status=429, headers={"Retry-After": "99"})

    client = HttpClient(max_retries=2)
    try:
        with pytest.raises(RateLimitError) as error:
            await client.get_json(await serve(handler), provider="enka", endpoint="fixture")
        assert error.value.retry_after == 99
    finally:
        await client.close()


async def test_non_json_errors_do_not_include_body_or_credentials(serve, caplog):
    async def handler(request):
        return web.Response(text="private-provider-body-marker")

    client = HttpClient(debug=True, max_retries=0)
    try:
        with caplog.at_level(logging.DEBUG, logger="hoyo"):
            with pytest.raises(ResponseValidationError) as error:
                await client.get_json(
                    await serve(handler),
                    provider="hoyolab",
                    endpoint="fixture",
                    cookies={"ltoken_v2": "private-token-marker"},
                )
        assert "private-token-marker" not in caplog.text + str(error.value)
        assert "private-provider-body-marker" not in caplog.text + str(error.value)
        assert "request.start" in caplog.text
    finally:
        await client.close()


async def test_borrowed_session_ownership(serve):
    async def handler(request):
        return web.json_response({"ok": True})

    async with aiohttp.ClientSession(cookie_jar=aiohttp.DummyCookieJar()) as session:
        client = HttpClient(session=session)
        await client.get_json(await serve(handler), provider="enka", endpoint="fixture")
        await client.close()
        await client.close()
        assert not session.closed
        with pytest.raises(ConfigurationError):
            await client.get_json("http://localhost", provider="enka", endpoint="fixture")


async def test_stateful_borrowed_sessions_rejected():
    async with aiohttp.ClientSession() as session:
        client = HttpClient(session=session)
        with pytest.raises(ConfigurationError, match="DummyCookieJar"):
            client.session()
        await client.close()


async def test_timeout_is_typed(serve):
    async def handler(request):
        await asyncio.sleep(0.05)
        return web.json_response({"ok": True})

    client = HttpClient(timeout=0.005, max_retries=0)
    try:
        with pytest.raises(RequestTimeoutError):
            await client.get_json(await serve(handler), provider="enka", endpoint="fixture")
    finally:
        await client.close()


async def test_borrowed_default_basic_auth_is_rejected():
    async with aiohttp.ClientSession(
        cookie_jar=aiohttp.DummyCookieJar(), auth=aiohttp.BasicAuth("fixture", "secret")
    ) as session:
        client = HttpClient(session=session)
        with pytest.raises(ConfigurationError, match="ambient authentication"):
            client.session()
        await client.close()


async def test_redirects_never_forward_credentials(serve):
    async def handler(request):
        return web.Response(status=302, headers={"Location": "https://invalid.example"})

    client = HttpClient(max_retries=0)
    try:
        with pytest.raises(TransportError):
            await client.get_json(
                await serve(handler),
                provider="hoyolab",
                endpoint="fixture",
                cookies={"ltoken_v2": "fixture-token"},
            )
    finally:
        await client.close()


def test_bounded_memory_cache_expiry_and_copy(monkeypatch):
    clock = [100.0]
    monkeypatch.setattr("hoyo.core.cache.time.monotonic", lambda: clock[0])
    cache = MemoryCache(max_size=1)
    cache.set("first", {"nested": []}, 1)
    cache.get("first")["nested"].append(1)
    assert cache.get("first")["nested"] == []
    cache.set("second", {"value": 1}, 1)
    assert cache.get("first") is None
    clock[0] += 2
    assert cache.get("second") is None


async def test_custom_cache_clear_and_disabled_storage(serve):
    calls = 0

    async def handler(request):
        nonlocal calls
        calls += 1
        return web.json_response({"calls": calls})

    url = await serve(handler)
    cache = MemoryCache()
    client = HttpClient(cache=cache)
    try:
        assert client.cache is cache and client.cache is not default_cache
        for _ in range(2):
            await client.get_json(url, provider="enka", endpoint="fixture", ttl=60)
        assert calls == 1
        cache.clear()
        await client.get_json(url, provider="enka", endpoint="fixture", ttl=60)
        assert calls == 2
    finally:
        await client.close()
    uncached = HttpClient(cache=NullCache())
    try:
        for _ in range(2):
            await uncached.get_json(url, provider="enka", endpoint="fixture", ttl=60)
        assert calls == 4
    finally:
        await uncached.close()
