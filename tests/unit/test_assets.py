import copy
from unittest.mock import AsyncMock

import pytest

from hoyo import AssetStore, Language
from hoyo.core.http import HttpClient
from hoyo.errors import AssetError, AssetUpdateError, TransportError


async def test_atomic_snapshot_roundtrip_and_failed_update_preserves_old(tmp_path, load_fixture):
    tables = load_fixture("assets")["tables"]
    sources = load_fixture("official_asset_sources")["sources"]
    transport = HttpClient(max_retries=0)

    async def response(url, *, endpoint, **kwargs):
        return (
            {"sha": "a" * 40}
            if endpoint == "revision"
            else copy.deepcopy(sources.get(endpoint, tables.get(endpoint)))
        )

    transport.get_json = AsyncMock(side_effect=response)
    store = AssetStore(tmp_path)
    try:
        update = await store.update(transport)
        assert update.files == 11
        before = (tmp_path / "snapshot.json").read_bytes()
        restored = AssetStore(tmp_path)
        transport.get_json.reset_mock()
        await restored.ensure(transport)
        transport.get_json.assert_not_called()
        assert restored.version == update.version
        assert all(restored.lookup("text_map", language.value) for language in Language)
        transport.get_json = AsyncMock(side_effect=TransportError("Fixture offline"))
        with pytest.raises(AssetUpdateError):
            await store.update(transport, force=True)
        assert (tmp_path / "snapshot.json").read_bytes() == before
        assert store.version == update.version
    finally:
        await transport.close()


async def test_corrupt_snapshot_is_not_silently_accepted(tmp_path):
    (tmp_path / "snapshot.json").write_text('{"schema_version": 1}')
    transport = HttpClient()
    transport.get_json = AsyncMock()
    try:
        with pytest.raises(AssetError):
            await AssetStore(tmp_path).ensure(transport)
        transport.get_json.assert_not_awaited()
    finally:
        await transport.close()
