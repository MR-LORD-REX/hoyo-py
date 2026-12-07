"""Independent public Enka client with no HoYoLAB credential lookup."""

from __future__ import annotations

from types import TracebackType

import aiohttp

from ...core.auth import validate_uid
from ...core.cache import Cache
from ...core.http import HttpClient
from ...core.locale import Language
from ...core.models import AssetPolicy
from .assets import AssetStore, AssetUpdateResult
from .models.showcase import EnkaShowcase
from .parsers.characters import parse_enka_showcase


class EnkaHSRClient:
    """Public featured-build client; assets are loaded lazily and updated explicitly.

    Args:
        lang: Supported Enka/HoYoLAB language code.
        session: Borrowed stateless aiohttp session, never closed by this client.
        timeout: Per-attempt request deadline in seconds.
        cache: Optional response cache; upstream TTL is honored.
        asset_store: Optional preloaded or custom-directory snapshot store.
        debug: Emit safe detailed events to the hoyo logger.
        max_retries: Maximum retries for transient idempotent failures.
    """

    def __init__(
        self,
        lang: Language | str = Language.ENGLISH,
        *,
        session: aiohttp.ClientSession | None = None,
        timeout: float = 20,
        cache: Cache | None = None,
        asset_store: AssetStore | None = None,
        debug: bool = False,
        max_retries: int = 2,
    ) -> None:
        self.lang = Language.parse(lang)
        self.assets = asset_store if asset_store is not None else AssetStore()
        self._http = HttpClient(
            session=session, timeout=timeout, cache=cache, debug=debug, max_retries=max_retries
        )

    async def __aenter__(self) -> EnkaHSRClient:
        self._http.session()
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        await self.close()

    async def close(self) -> None:
        """Cancel this client's requests and close only its owned HTTP session."""
        await self._http.close()

    async def update_assets(self, *, force: bool = False) -> AssetUpdateResult:
        """Atomically refresh all revision-pinned multilingual HSR asset tables.

        Args:
            force: Mark an intentional explicit refresh; updates revalidate all sources.
        Returns:
            AssetUpdateResult with version, source revisions, file count and snapshot path.
        Raises:
            AssetUpdateError: Download/validation failed; the old snapshot is preserved.
        """
        return await self.assets.update(self._http, force=force)

    async def fetch_showcase(
        self, uid: int | str, *, asset_policy: AssetPolicy = AssetPolicy.STRICT
    ) -> EnkaShowcase:
        """Fetch public featured builds without any HoYoLAB cookies.

        Args:
            uid: Public target game UID.
            asset_policy: Fail on required missing metadata, or explicitly return partial data.
        Returns:
            EnkaShowcase with shared Character objects, player information and cache TTL.
        Raises:
            MissingAssetError: Metadata cannot enrich a character; update assets before retrying.
            AssetUpdateError: Initial asset acquisition failed.
            APIError: Public API maintenance, rate limit, transport, or schema failure.
        """
        target = validate_uid(uid)
        raw = await self._http.get_json(
            f"https://enka.network/api/hsr/uid/{target}",
            provider="enka",
            endpoint="showcase",
            ttl=60,
            respect_ttl=True,
        )
        await self.assets.ensure(self._http)
        return parse_enka_showcase(raw, self.lang, self.assets, asset_policy)
