"""Independent public Enka client with no HoYoLAB credential lookup."""

from __future__ import annotations

from collections.abc import Callable
from types import TracebackType
from typing import Any, TypeVar

import aiohttp

from ...core.auth import validate_uid
from ...core.cache import Cache
from ...core.errors import ConfigurationError, RecordUnavailableError, ResponseValidationError
from ...core.http import HttpClient
from ...core.locale import Language
from ...core.models import AssetPolicy, Issue, VerificationResult
from ...core.observability import HttpObserver
from .assets import AssetLoadResult, AssetStore, AssetUpdateResult
from .endpoints import ENKA_UID_URL
from .models.character import Player
from .models.characters import EnkaCharacter, EnkaCharacters
from .models.profile import EnkaProfile
from .parsers.characters import (
    parse_enka_characters,
    parse_enka_player,
    parse_enka_profile,
    validate_character_id,
)

Parsed = TypeVar("Parsed")


class EnkaHSRClient:
    """Public featured-build client; assets are loaded lazily and updated explicitly.

    Args:
        lang: Supported Enka/HoYoLAB language code.
        session: Borrowed stateless aiohttp session, never closed by this client.
        timeout: Per-attempt request deadline in seconds.
        cache: Optional cache; the shared process-wide default honors upstream TTL.
        asset_store: Optional preloaded or custom-directory snapshot store.
        debug: Emit safe detailed events to the hoyo logger.
        max_retries: Maximum retries for transient idempotent failures.
        observer: Optional synchronous callback receiving redacted HttpEvent records.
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
        observer: HttpObserver | None = None,
    ) -> None:
        self.lang = Language.parse(lang)
        self.assets = asset_store if asset_store is not None else AssetStore()
        self._http = HttpClient(
            session=session,
            timeout=timeout,
            cache=cache,
            debug=debug,
            max_retries=max_retries,
            observer=observer,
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

    async def load_assets(
        self, *, refresh: bool = False, allow_stale: bool = True
    ) -> AssetLoadResult:
        """Preload HSR metadata before serving requests.

        Args:
            refresh: Download a new revision-pinned snapshot even when one is loaded.
            allow_stale: Keep a valid loaded snapshot if a requested refresh fails.
        Returns:
            AssetLoadResult identifying the loaded snapshot and whether it is stale.
        Raises:
            AssetUpdateError: Initial loading fails or a refresh fails with stale fallback disabled.
        """
        return await self.assets.load(self._http, refresh=refresh, allow_stale=allow_stale)

    def _parse_response(
        self,
        parser: Callable[..., Parsed],
        endpoint: str,
        *args: Any,
        **kwargs: Any,
    ) -> Parsed:
        try:
            return parser(*args, **kwargs)
        except ResponseValidationError as error:
            self._http.event(
                "response.validation_error",
                "enka",
                endpoint,
                status=error.status,
                retcode=error.retcode,
                error=type(error).__name__,
            )
            raise

    async def _fetch_raw(self, uid: int | str) -> dict[str, Any]:
        target = validate_uid(uid)
        raw = await self._http.get_json(
            ENKA_UID_URL.format(uid=target),
            provider="enka",
            endpoint="showcase",
            ttl=60,
            respect_ttl=True,
        )
        if str(raw.get("uid")) != target:
            self._http.event(
                "response.validation_error",
                "enka",
                "showcase",
                error="ResponseValidationError",
            )
            raise ResponseValidationError(
                "Enka response does not match the requested game UID.",
                provider="enka",
                endpoint="showcase",
            )
        return raw

    async def fetch_characters(
        self, uid: int | str, *, asset_policy: AssetPolicy = AssetPolicy.STRICT
    ) -> EnkaCharacters:
        """Fetch public featured builds without any HoYoLAB cookies.

        Args:
            uid: Public target game UID.
            asset_policy: Fail on required missing metadata, or explicitly return partial data.
        Returns:
            EnkaCharacters with shared Character objects, player information and cache TTL.
        Raises:
            MissingAssetError: Metadata cannot enrich a character; update assets before retrying.
            AssetUpdateError: Initial asset acquisition failed.
            APIError: Public API maintenance, rate limit, transport, or schema failure.
        """
        raw = await self._fetch_raw(uid)
        await self.assets.ensure(self._http)
        return self._parse_response(
            parse_enka_characters, "showcase", raw, self.lang, self.assets, asset_policy
        )

    async def fetch_profile(
        self, uid: int | str, *, asset_policy: AssetPolicy = AssetPolicy.STRICT
    ) -> EnkaProfile:
        """Fetch public player information and compact featured characters.

        Args:
            uid: Public target game UID.
            asset_policy: Strict required metadata or explicit nullable partial summaries.
        Returns:
            EnkaProfile with the same player/envelope as fetch_characters and compact entries.
        Raises:
            MissingAssetError: Required name/path/icon metadata is unavailable.
            APIError: Upstream access, transport or schema failure.
        """
        raw = await self._fetch_raw(uid)
        await self.assets.ensure(self._http)
        return self._parse_response(
            parse_enka_profile, "showcase", raw, self.lang, self.assets, asset_policy
        )

    async def fetch_character(
        self,
        uid: int | str,
        character_id: int | str,
        *,
        asset_policy: AssetPolicy = AssetPolicy.STRICT,
    ) -> EnkaCharacter:
        """Fetch one exact public character/form ID with the full player envelope.

        Args:
            uid: Public target game UID.
            character_id: Exact ID returned by fetch_profile.
            asset_policy: Strict required metadata or explicit best-effort parsing.
        Returns:
            EnkaCharacter with character rather than a characters list.
        Raises:
            CharacterNotFoundError: The ID is absent from the featured showcase.
            APIError: Upstream access, transport or schema failure.
        """
        identifier = validate_character_id(character_id)
        raw = await self._fetch_raw(uid)
        await self.assets.ensure(self._http)
        result = self._parse_response(
            parse_enka_characters,
            "showcase",
            raw,
            self.lang,
            self.assets,
            asset_policy,
            character_id=identifier,
        )
        return EnkaCharacter(
            meta=result.meta,
            uid=result.uid,
            player=result.player,
            ttl=result.ttl,
            region=result.region,
            scope=result.scope,
            character=result.characters[0],
        )

    async def verify_uid(
        self, uid: int | str, *, asset_policy: AssetPolicy = AssetPolicy.STRICT
    ) -> VerificationResult[Player]:
        """Check a public UID and return only its player information and success status.

        Args:
            uid: Target game UID to check.
            asset_policy: Strict avatar metadata or an explicit partial player icon.
        Returns:
            VerificationResult with player on success; no character builds are parsed.
        Raises:
            APIError: Network, rate limit, maintenance or response-schema failure.
        """
        try:
            raw = await self._fetch_raw(uid)
            await self.assets.ensure(self._http)
            player, issues = self._parse_response(
                parse_enka_player, "showcase", raw, self.assets, asset_policy
            )
            return VerificationResult[Player](
                success=True, player=player, issue=issues[0] if issues else None
            )
        except (ConfigurationError, RecordUnavailableError) as error:
            return VerificationResult[Player](
                success=False, issue=Issue(code=type(error).__name__, message=str(error))
            )
