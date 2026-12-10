"""Typed HoYoLAB HSR operations with explicit owner credentials."""

from __future__ import annotations

import asyncio
from pathlib import Path
from types import TracebackType
from typing import Any, TypeVar

import aiohttp
from pydantic import ValidationError

from ...core.auth import CookieInput, RequestIdentity, check_owner, coerce_credentials, validate_uid
from ...core.cache import Cache
from ...core.config import resolve_defaults
from ...core.errors import (
    APIError,
    AssetError,
    AuthenticationError,
    ConfigurationError,
    RecordUnavailableError,
    ResponseValidationError,
    UIDMismatchError,
    VerificationRequiredError,
)
from ...core.http import HttpClient
from ...core.locale import Language
from ...core.models import AssetPolicy, Issue, Model, PlayerInfo, ResponseMeta, VerificationResult
from ...core.observability import HttpObserver
from ...providers.hoyolab.api import HoYoLABAPI
from ...providers.hoyolab.endpoints import RECORD_CARD, HoYoLABEndpoint
from . import endpoints as routes
from .assets import AssetLoadResult, AssetStore
from .enums import Mode, Schedule, Server
from .models.calendar import Banners, Calendar, EndgameSchedules, Events
from .models.characters import OwnedCharacter, OwnedCharacters
from .models.endgame import AnomalyRecords, CurrencyWars, EndgameRecord
from .models.notes import Notes
from .models.profile import EndgameSummary, Info, Profile, Section
from .models.progress import AchievementProgress, ExplorationProgress, Overview
from .parsers.characters import (
    parse_owner_characters,
    parse_owner_summaries,
    select_characters,
    validate_character_id,
)
from .parsers.promotions import ASCENSION_BREAKPOINTS

Record = TypeVar("Record", bound=Model)


class HSRClient:
    """Asynchronous international HoYoLAB client.

    Args:
        cookies: General account cookie pair or Credentials; otherwise resolve configuration.
        game_uid: That general account's game UID, not its HoYoLAB account ID.
        server: Explicit default-account server; other target regions are inferred separately.
        lang: Enka language key or HoYoLAB locale code, default English.
        env_file: Exact optional .env path; None disables file loading.
        session: Borrowed aiohttp session using DummyCookieJar; never closed by the SDK.
        timeout: Per-attempt total deadline in seconds.
        cache: Optional response cache; defaults to the shared process-wide memory cache.
        debug: Emit detailed safe events to the application's hoyo logger.
        observer: Optional synchronous callback receiving redacted HttpEvent records.
        max_retries: Maximum idempotent retries after the first HTTP attempt.
        asset_store: Optional metadata store, loaded lazily for equipped light-cone paths
            and detailed HP/ATK/DEF. Native character totals retain their displayed values.

    Raises:
        ConfigurationError: Missing/invalid credentials, UID, locale, or settings.
    """

    def __init__(
        self,
        cookies: CookieInput | None = None,
        *,
        game_uid: int | str | None = None,
        server: Server | str | None = None,
        lang: Language | str = Language.ENGLISH,
        env_file: str | Path | None = ".env",
        session: aiohttp.ClientSession | None = None,
        timeout: float = 20,
        cache: Cache | None = None,
        debug: bool = False,
        max_retries: int = 2,
        asset_store: AssetStore | None = None,
        observer: HttpObserver | None = None,
    ) -> None:
        self._credentials, self.game_uid = resolve_defaults(
            cookies, game_uid, env_file, uid_env_key="HSR_GAME_UID"
        )
        self.lang = Language.parse(lang)
        self.server = Server(server) if server is not None else Server.for_uid(self.game_uid)
        self.assets = asset_store if asset_store is not None else AssetStore()
        self._http = HttpClient(
            session=session,
            timeout=timeout,
            cache=cache,
            debug=debug,
            max_retries=max_retries,
            observer=observer,
        )
        self._api = HoYoLABAPI(self._http, self.lang)

    async def __aenter__(self) -> HSRClient:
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
        """Close owned HTTP resources; safe to call repeatedly."""
        await self._http.close()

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

    def _identity(
        self,
        uid: int | str | None,
        private: CookieInput | None,
        server: Server | str | None,
        access: str = "public",
    ) -> RequestIdentity:
        if access == "owner":
            credentials = coerce_credentials(private)
        else:
            credentials = self._credentials if private is None else coerce_credentials(private)
        if access == "general":
            if private is None:
                if uid is not None and validate_uid(uid) != self.game_uid:
                    raise ConfigurationError(
                        "A general-method UID override also requires private_cookies."
                    )
                target = self.game_uid
            else:
                value = uid if uid is not None else credentials.game_uid
                if value is None:
                    raise ConfigurationError(
                        "Supply uid or private_cookies.game_uid for an override."
                    )
                target = validate_uid(value)
        else:
            if uid is None:
                raise ConfigurationError("An explicit target UID is required.")
            target = validate_uid(uid)
        if access in {"owner", "general"}:
            check_owner(credentials, target)
        selected = (
            Server(server)
            if server is not None
            else (self.server if target == self.game_uid else Server.for_uid(target))
        )
        return RequestIdentity(target, selected.value, credentials)

    def _parse(
        self, model: type[Record], payload: dict[str, Any], endpoint: HoYoLABEndpoint, **extra: Any
    ) -> Record:
        self._http.event("parse.start", "hoyolab", endpoint.path)
        try:
            return model.model_validate(
                {**payload, **extra, "meta": ResponseMeta(provider="hoyolab", language=self.lang)}
            )
        except ValidationError:
            error = ResponseValidationError(
                "Unsupported HoYoLAB response schema.", endpoint=endpoint.path
            )
            self._observe_validation(error, endpoint.path)
            raise error from None

    async def fetch_notes(
        self, uid: int | str, *, private_cookies: CookieInput, server: Server | str | None = None
    ) -> Notes:
        """Fetch private real-time notes with explicitly supplied matching owner cookies.

        Args:
            uid: Owner game UID.
            private_cookies: Required per-call owner cookie pair; no default fallback.
            server: Optional explicit target region.
        Returns:
            Notes with stamina, assignments, training, weekly counts and UTC times.
        Raises:
            MissingCredentialsError: Explicit owner cookies are absent/invalid.
            UIDMismatchError: Declared cookie owner and requested UID disagree.
            APIError: Upstream authentication, privacy, network or schema failure.
        """
        data = await self._api.fetch(
            routes.NOTES, self._identity(uid, private_cookies, server, "owner")
        )
        return self._parse(Notes, data, routes.NOTES)

    async def fetch_characters(
        self,
        uid: int | str,
        *,
        private_cookies: CookieInput,
        server: Server | str | None = None,
        asset_policy: AssetPolicy = AssetPolicy.STRICT,
    ) -> OwnedCharacters:
        """Fetch all detailed owner builds, including characters outside the public showcase.

        Args:
            uid: Owner game UID.
            private_cookies: Required per-call matching owner credentials.
            server: Optional explicit region.
            asset_policy: Strict required mappings/metadata or explicit best-effort builds.
        Returns:
            OwnedCharacters with player identity and shared detailed Character models.
        Raises:
            MissingAssetError: A required semantic mapping is unavailable.
            AssetError: Promotion or light-cone metadata could not be loaded in strict mode.
            RecordUnavailableError: Character details are not accessible to these cookies.
            APIError: Provider/network/schema failure; no public/Enka fallback occurs.
        """
        identity = self._identity(uid, private_cookies, server, "owner")
        (player, _), data = await asyncio.gather(
            self._owner_data(identity),
            self._api.fetch(routes.CHARACTERS, identity, {"need_wiki": "true"}),
        )
        asset_issue = await self._prepare_character_assets(data, asset_policy)
        try:
            result = parse_owner_characters(
                data, identity.uid, self.lang, asset_policy, assets=self.assets, player=player
            )
        except ResponseValidationError as error:
            self._observe_validation(error, routes.CHARACTERS.path)
            raise
        if asset_issue is not None:
            result.meta.issues.append(asset_issue)
        return result

    async def _prepare_character_assets(
        self,
        data: dict[str, Any],
        policy: AssetPolicy,
        character_id: int | None = None,
    ) -> Issue | None:
        entries = data.get("avatar_list")
        if not isinstance(entries, list):
            error = ResponseValidationError(
                "Unsupported owner character list.", endpoint=routes.CHARACTERS.path
            )
            self._observe_validation(error, routes.CHARACTERS.path)
            raise error
        try:
            entries = select_characters(entries, "id", character_id, "hoyolab")
        except ResponseValidationError as error:
            self._observe_validation(error, routes.CHARACTERS.path)
            raise
        if any(
            entry.get("level") in ASCENSION_BREAKPOINTS
            or bool(entry.get("relics") or entry.get("ornaments"))
            or isinstance(entry.get("equip"), dict)
            and entry["equip"].get("id")
            for entry in entries
        ):
            try:
                await self.assets.ensure(self._http)
            except AssetError as error:
                if policy == AssetPolicy.STRICT:
                    raise
                return Issue(code=type(error).__name__, message=str(error))
        return None

    async def _owner_data(self, identity: RequestIdentity) -> tuple[PlayerInfo, dict[str, Any]]:
        card, index = await asyncio.gather(
            self._api.fetch(
                RECORD_CARD, identity, {"uid": identity.credentials.as_cookies()["ltuid_v2"]}
            ),
            self._api.fetch(routes.INDEX, identity),
        )
        try:
            Overview.model_validate(index["stats"])
            artwork = PlayerInfo(
                uid=identity.uid,
                profile_icon=index.get("cur_head_icon_url") or None,
                background_image=index.get("phone_background_image_url") or None,
            )
        except (ValidationError, KeyError, TypeError, ValueError):
            error = ResponseValidationError(
                "Unsupported owner index response.", endpoint=routes.INDEX.path
            )
            self._observe_validation(error, routes.INDEX.path)
            raise error from None
        try:
            roles = card["list"]
            if not isinstance(roles, list) or any(not isinstance(role, dict) for role in roles):
                raise TypeError("Unsupported role list")
            matching = [
                role
                for role in roles
                if str(role.get("game_id")) == str(routes.GAME_ID)
                and str(role.get("game_role_id")) == identity.uid
                and role.get("region") == identity.server
                and role.get("has_role", True)
            ]
            if not matching:
                raise UIDMismatchError(
                    "The cookie account has no matching HSR game UID and region."
                )
            role = matching[0]
            player = PlayerInfo(
                uid=identity.uid,
                nickname=role.get("nickname") or None,
                level=role.get("level"),
                region=identity.server,
                region_name=role.get("region_name") or None,
                profile_icon=artwork.profile_icon,
                background_image=artwork.background_image,
            )
            return player, index
        except (ValidationError, KeyError, TypeError, ValueError) as error:
            if isinstance(error, UIDMismatchError):
                raise
            validation_error = ResponseValidationError(
                "Unsupported owner identity response.", endpoint=RECORD_CARD.path
            )
            self._observe_validation(validation_error, RECORD_CARD.path)
            raise validation_error from None

    async def fetch_character(
        self,
        uid: int | str,
        character_id: int | str,
        *,
        private_cookies: CookieInput,
        server: Server | str | None = None,
        asset_policy: AssetPolicy = AssetPolicy.STRICT,
    ) -> OwnedCharacter:
        """Return the owner's identity and one exact detailed character/form ID.

        Args:
            uid: Owner game UID.
            character_id: Exact character ID returned by fetch_profile.
            private_cookies: Required per-call matching owner cookies.
            server: Optional explicit target region.
            asset_policy: Strict required mappings or explicit best-effort parsing.
        Returns:
            OwnedCharacter containing player and one detailed character.
        Raises:
            CharacterNotFoundError: The character is absent from the owned roster.
            AssetError: Light-cone metadata could not be loaded in strict mode.
            APIError: Authentication, access, transport or schema failure.
        """
        identifier = validate_character_id(character_id)
        identity = self._identity(uid, private_cookies, server, "owner")
        (player, _), data = await asyncio.gather(
            self._owner_data(identity),
            self._api.fetch(routes.CHARACTERS, identity, {"need_wiki": "true"}),
        )
        asset_issue = await self._prepare_character_assets(data, asset_policy, identifier)
        try:
            result = parse_owner_characters(
                data,
                identity.uid,
                self.lang,
                asset_policy,
                assets=self.assets,
                player=player,
                character_id=identifier,
            )
        except ResponseValidationError as error:
            self._observe_validation(error, routes.CHARACTERS.path)
            raise
        if asset_issue is not None:
            result.meta.issues.append(asset_issue)
        return OwnedCharacter(
            meta=result.meta, uid=result.uid, player=player, character=result.characters[0]
        )

    async def verify_cookies(
        self,
        uid: int | str,
        *,
        private_cookies: CookieInput,
        server: Server | str | None = None,
    ) -> VerificationResult[PlayerInfo]:
        """Verify explicit owner cookies using the record card and authenticated index.

        Args:
            uid: Expected owner game UID; the account ID is read from the cookies.
            private_cookies: Required per-call cookie pair to check.
            server: Optional explicit expected region.
        Returns:
            VerificationResult with player/icons on success, or a safe failure issue.
        Raises:
            APIError: Network, rate limit, verification challenge or response-schema failure.
        """
        try:
            identity = self._identity(uid, private_cookies, server, "owner")
            player, _ = await self._owner_data(identity)
            return VerificationResult[PlayerInfo](success=True, player=player)
        except (ConfigurationError, AuthenticationError, RecordUnavailableError) as error:
            return VerificationResult[PlayerInfo](
                success=False, issue=Issue(code=type(error).__name__, message=str(error))
            )

    async def fetch_achievements(
        self, uid: int | str, *, private_cookies: CookieInput, server: Server | str | None = None
    ) -> AchievementProgress:
        """Return private achievement categories/medals for uid using explicit owner cookies.

        Args:
            uid: Owner game UID.
            private_cookies: Required matching cookie pair.
            server: Optional region override.
        Returns:
            AchievementProgress with integer medal and category counts.
        Raises:
            APIError: Provider, access, transport, or schema failure.
        """
        data = await self._api.fetch(
            routes.ACHIEVEMENTS, self._identity(uid, private_cookies, server, "owner")
        )
        return self._parse(AchievementProgress, data, routes.ACHIEVEMENTS)

    async def fetch_exploration(
        self, uid: int | str, *, private_cookies: CookieInput, server: Server | str | None = None
    ) -> ExplorationProgress:
        """Return private world/map treasure progress, not unverified quest completion.

        Args:
            uid: Owner game UID.
            private_cookies: Required matching owner cookies.
            server: Optional target region.
        Returns:
            ExplorationProgress grouped into worlds and map entrances.
        Raises:
            APIError: Provider, access, transport, or schema failure.
        """
        data = await self._api.fetch(
            routes.EXPLORATION, self._identity(uid, private_cookies, server, "owner")
        )
        return self._parse(ExplorationProgress, data, routes.EXPLORATION)

    async def fetch_calendar(
        self,
        *,
        private_cookies: CookieInput | None = None,
        uid: int | str | None = None,
        server: Server | str | None = None,
    ) -> Calendar:
        """Return the default owner's complete calendar or an explicitly overridden owner's.

        Args:
            private_cookies: Optional override pair; uid or its game_uid must accompany it.
            uid: Override owner UID; a different UID requires private_cookies.
            server: Optional target region.
        Returns:
            Calendar separating events, banner pools and endgame schedules.
        Raises:
            ConfigurationError: The override is incomplete or inconsistent.
            APIError: The account/calendar is inaccessible or the request fails.
        """
        identity = self._identity(uid, private_cookies, server, "general")
        return self._parse(
            Calendar,
            await self._api.fetch(routes.CALENDAR, identity),
            routes.CALENDAR,
        )

    async def fetch_events(
        self,
        *,
        private_cookies: CookieInput | None = None,
        uid: int | str | None = None,
        server: Server | str | None = None,
    ) -> Events:
        """Return only event activities; default account or explicit owner override.

        Args:
            private_cookies: Optional override pair, with uid or declared game_uid.
            uid: Override owner UID.
            server: Optional target region.
        Returns:
            Events with activities and server time; shares fetch_calendar's cache.
        Raises:
            ConfigurationError: Incomplete override.
            APIError: Calendar request or validation failed.
        """
        calendar = await self.fetch_calendar(
            private_cookies=private_cookies, uid=uid, server=server
        )
        return Events(meta=calendar.meta, events=calendar.events, server_time=calendar.server_time)

    async def fetch_endgames(
        self,
        *,
        private_cookies: CookieInput | None = None,
        uid: int | str | None = None,
        server: Server | str | None = None,
    ) -> EndgameSchedules:
        """Return available/upcoming endgame schedules, excluding event activities.

        Args:
            private_cookies: Optional override account pair, accompanied by its UID.
            uid: Override UID or None to use the declared/default owner.
            server: Optional target region.
        Returns:
            EndgameSchedules with separate available/upcoming lists, never player records.
        Raises:
            ConfigurationError: Incomplete override.
            APIError: Calendar request or validation failed.
        """
        calendar = await self.fetch_calendar(
            private_cookies=private_cookies, uid=uid, server=server
        )
        return EndgameSchedules(
            meta=calendar.meta, schedules=calendar.endgames, server_time=calendar.server_time
        )

    async def fetch_banners(
        self,
        *,
        private_cookies: CookieInput | None = None,
        uid: int | str | None = None,
        server: Server | str | None = None,
    ) -> Banners:
        """Return character/light-cone warp schedules from the authenticated calendar.

        Args:
            private_cookies: Optional owner override cookies, with matching UID metadata.
            uid: Optional override game UID.
            server: Optional target region.
        Returns:
            Banners with separate character and light-cone pools.
        Raises:
            ConfigurationError: Incomplete override.
            APIError: Calendar request or validation failed.
        """
        calendar = await self.fetch_calendar(
            private_cookies=private_cookies, uid=uid, server=server
        )
        return Banners(
            meta=calendar.meta,
            characters=calendar.character_banners,
            light_cones=calendar.light_cone_banners,
            server_time=calendar.server_time,
        )

    async def _endgame(
        self,
        mode: Mode,
        endpoint: HoYoLABEndpoint,
        uid: int | str,
        schedule: Schedule,
        need_all: bool,
        private: CookieInput | None,
        server: Server | str | None,
    ) -> EndgameRecord:
        selection = Schedule(schedule)
        payload = await self._api.fetch(
            endpoint,
            self._identity(uid, private, server),
            {"schedule_type": selection.value, "need_all": str(need_all).lower()},
        )
        return self._parse(EndgameRecord, payload, endpoint, mode=mode, schedule=selection)

    async def fetch_moc(
        self,
        uid: int | str,
        *,
        schedule: Schedule = Schedule.CURRENT,
        need_all: bool = False,
        private_cookies: CookieInput | None = None,
        server: Server | str | None = None,
    ) -> EndgameRecord:
        """Return a public target's Memory of Chaos records.

        Args:
            uid: Required target game UID.
            schedule: Current or previous period.
            need_all: Request all floor details instead of summary data.
            private_cookies: Optional authentication override; target need not be the owner.
            server: Optional target server.
        Returns:
            EndgameRecord with mode, selected period, stars and available floor/team details.
        Raises:
            APIError: Authentication, access, transport or schema failure.
        """
        return await self._endgame(
            Mode.MOC, routes.MEMORY_OF_CHAOS, uid, schedule, need_all, private_cookies, server
        )

    async def fetch_pf(
        self,
        uid: int | str,
        *,
        schedule: Schedule = Schedule.CURRENT,
        need_all: bool = False,
        private_cookies: CookieInput | None = None,
        server: Server | str | None = None,
    ) -> EndgameRecord:
        """Return public Pure Fiction records; parameters/errors match fetch_moc.

        Args:
            uid: Required target game UID.
            schedule: Current or previous period.
            need_all: Include full stage/team detail when available.
            private_cookies: Optional authentication override.
            server: Optional target region.
        Returns:
            EndgameRecord for Pure Fiction, retaining mode-specific additions.
        Raises:
            APIError: Authentication, privacy, transport or schema failure.
        """
        return await self._endgame(
            Mode.PURE_FICTION, routes.PURE_FICTION, uid, schedule, need_all, private_cookies, server
        )

    async def fetch_shadow(
        self,
        uid: int | str,
        *,
        schedule: Schedule = Schedule.CURRENT,
        need_all: bool = False,
        private_cookies: CookieInput | None = None,
        server: Server | str | None = None,
    ) -> EndgameRecord:
        """Return public Apocalyptic Shadow records for an explicit target and period.

        Args:
            uid: Required target game UID.
            schedule: Current or previous period.
            need_all: Include full stage/team detail when available.
            private_cookies: Optional authentication override.
            server: Optional target region.
        Returns:
            EndgameRecord for Apocalyptic Shadow.
        Raises:
            APIError: Authentication, privacy, transport or schema failure.
        """
        return await self._endgame(
            Mode.SHADOW, routes.APOCALYPTIC_SHADOW, uid, schedule, need_all, private_cookies, server
        )

    async def fetch_anomaly(
        self,
        uid: int | str,
        *,
        private_cookies: CookieInput | None = None,
        server: Server | str | None = None,
    ) -> AnomalyRecords:
        """Return the target's currently exposed Anomaly Arbitration records.

        Args:
            uid: Required target UID.
            private_cookies: Optional authentication override.
            server: Optional region.
        Returns:
            AnomalyRecords with periods, boss/mob clears and reported best summary.
        Raises:
            APIError: Authentication, access, transport or schema failure.
        """
        data = await self._api.fetch(
            routes.ANOMALY, self._identity(uid, private_cookies, server), {"schedule_type": "1"}
        )
        return self._parse(AnomalyRecords, data, routes.ANOMALY)

    async def fetch_cw(
        self,
        uid: int | str,
        *,
        private_cookies: CookieInput | None = None,
        server: Server | str | None = None,
    ) -> CurrencyWars:
        """Return public Currency Wars rank/progress and recent run archives.

        Args:
            uid: Required target game UID.
            private_cookies: Optional authentication override.
            server: Optional region.
        Returns:
            CurrencyWars with a typed brief, run outcomes, lineups and equipment.
        Raises:
            APIError: Authentication, access, transport or schema failure.
        """
        data = await self._api.fetch(
            routes.CURRENCY_WAR, self._identity(uid, private_cookies, server)
        )
        return self._parse(CurrencyWars, data, routes.CURRENCY_WAR)

    async def fetch_info(
        self,
        uid: int | str,
        *,
        schedule: Schedule = Schedule.CURRENT,
        strict: bool = False,
        private_cookies: CookieInput | None = None,
        server: Server | str | None = None,
    ) -> Info:
        """Compose public identity, counts and concise mode summaries with partial states.

        Args:
            uid: Required target UID.
            schedule: Current/previous MoC/PF/Shadow period; not a lifetime-history query.
            strict: Raise for any unavailable/failed mode instead of returning partial sections.
            private_cookies: Optional authentication override.
            server: Optional target region.
        Returns:
            Info with PlayerInfo, personal icons and independent typed endgame sections.
        Raises:
            APIError: Core identity/overview failure, or a section failure in strict mode.
        """
        identity = self._identity(uid, private_cookies, server)
        overview_data, basic_data = await asyncio.gather(
            self._api.fetch(routes.INDEX, identity),
            self._api.fetch(routes.BASIC_INFO, identity),
        )
        try:
            overview = Overview.model_validate(overview_data["stats"])
        except (ValidationError, KeyError, TypeError):
            error = ResponseValidationError(
                "Unsupported public overview response.", endpoint=routes.INDEX.path
            )
            self._observe_validation(error, routes.INDEX.path)
            raise error from None
        try:
            player = PlayerInfo(
                uid=identity.uid,
                nickname=basic_data["nickname"] or None,
                level=basic_data["level"],
                region=basic_data["region"],
                profile_icon=basic_data.get("avatar")
                or overview_data.get("cur_head_icon_url")
                or None,
                background_image=overview_data.get("phone_background_image_url") or None,
            )
            if player.region != identity.server:
                raise ValueError("Unexpected player region")
        except (ValidationError, KeyError, TypeError, ValueError):
            error = ResponseValidationError(
                "Unsupported public player response.", endpoint=routes.BASIC_INFO.path
            )
            self._observe_validation(error, routes.BASIC_INFO.path)
            raise error from None
        mode_results = await asyncio.gather(
            self.fetch_moc(uid, schedule=schedule, private_cookies=private_cookies, server=server),
            self.fetch_pf(uid, schedule=schedule, private_cookies=private_cookies, server=server),
            self.fetch_shadow(
                uid, schedule=schedule, private_cookies=private_cookies, server=server
            ),
            self.fetch_anomaly(uid, private_cookies=private_cookies, server=server),
            self.fetch_cw(uid, private_cookies=private_cookies, server=server),
            return_exceptions=True,
        )
        sections: list[Any] = []
        for result in mode_results:
            if isinstance(result, BaseException):
                if isinstance(result, (AuthenticationError, VerificationRequiredError)) or strict:
                    raise result
                if not isinstance(result, APIError):
                    raise result
                sections.append(
                    Section(
                        status="unavailable"
                        if isinstance(result, RecordUnavailableError)
                        else "failed",
                        issue=Issue(
                            code=type(result).__name__,
                            message=str(result),
                            endpoint=result.endpoint,
                            retcode=result.retcode,
                        ),
                    )
                )
            elif isinstance(result, EndgameRecord):
                summary = EndgameSummary.model_validate(
                    result.model_dump(include=set(EndgameSummary.model_fields))
                )
                sections.append(
                    Section(
                        status="not_played" if result.has_data is False else "available",
                        data=summary,
                    )
                )
            elif isinstance(result, AnomalyRecords):
                sections.append(
                    Section(
                        status="available"
                        if any(record.has_data for record in result.records)
                        else "not_played",
                        data=result.best,
                    )
                )
            elif isinstance(result, CurrencyWars):
                sections.append(
                    Section(
                        status="available" if result.brief.has_played else "not_played",
                        data=result.brief,
                    )
                )
        return Info(
            meta=ResponseMeta(provider="hoyolab", language=self.lang),
            uid=identity.uid,
            region=identity.server,
            player=player,
            profile_icon=player.profile_icon,
            background_image=player.background_image,
            overview=overview,
            moc=sections[0],
            pure_fiction=sections[1],
            shadow=sections[2],
            anomaly=sections[3],
            currency_wars=sections[4],
        )

    async def fetch_profile(
        self,
        uid: int | str,
        *,
        private_cookies: CookieInput,
        schedule: Schedule = Schedule.CURRENT,
        strict: bool = False,
        server: Server | str | None = None,
        asset_policy: AssetPolicy = AssetPolicy.STRICT,
    ) -> Profile:
        """Return owner info, verified player identity and all compact owned characters.

        Args:
            uid: Owner game UID.
            private_cookies: Required per-call matching owner credentials.
            schedule: Current/previous period for supported endgame summaries.
            strict: Raise for unavailable/failed endgame sections.
            server: Optional explicit target region.
            asset_policy: Strict light-cone path metadata or explicit best-effort summaries.
        Returns:
            Profile with all Info fields, player and compact characters.
        Raises:
            UIDMismatchError: The cookie account does not own this UID and region.
            MissingAssetError: A required compact equipment mapping is unavailable.
            APIError: Authentication, access, transport or schema failure.
        """
        identity = self._identity(uid, private_cookies, server, "owner")
        info, (player, index) = await asyncio.gather(
            self.fetch_info(
                uid,
                schedule=schedule,
                strict=strict,
                private_cookies=private_cookies,
                server=server,
            ),
            self._owner_data(identity),
        )
        entries = index.get("avatar_list")
        if not isinstance(entries, list) or any(not isinstance(entry, dict) for entry in entries):
            error = ResponseValidationError(
                "Unsupported compact owner roster.", endpoint=routes.INDEX.path
            )
            self._observe_validation(error, routes.INDEX.path)
            raise error
        if any(
            isinstance(entry.get("equip"), dict) and entry["equip"].get("id") for entry in entries
        ):
            await self.assets.ensure(self._http)
        try:
            characters, issues = parse_owner_summaries(index, self.assets, asset_policy)
        except ResponseValidationError as error:
            self._observe_validation(error, routes.INDEX.path)
            raise
        meta = info.meta.model_copy(update={"issues": [*info.meta.issues, *issues]})
        return Profile(
            **info.model_dump(exclude={"meta", "player"}),
            meta=meta,
            player=player,
            characters=characters,
        )

    fetch_memory_of_chaos = fetch_moc
    fetch_pure_fiction = fetch_pf
    fetch_currency_war = fetch_cw

    def _observe_validation(self, error: ResponseValidationError, endpoint: str) -> None:
        self._http.event(
            "response.validation_error",
            "hoyolab",
            endpoint,
            status=error.status,
            retcode=error.retcode,
            error=type(error).__name__,
        )
