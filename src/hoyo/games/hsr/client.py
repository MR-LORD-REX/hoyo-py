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
    AuthenticationError,
    ConfigurationError,
    RecordUnavailableError,
    ResponseValidationError,
    VerificationRequiredError,
)
from ...core.http import HttpClient
from ...core.locale import Language
from ...core.models import AssetPolicy, Issue, Model, ResponseMeta
from ...providers.hoyolab.api import HoYoLABAPI
from .assets import AssetStore
from .enums import Mode, Schedule, Server
from .models.calendar import Banners, Calendar, EndgameSchedules, Events
from .models.endgame import AnomalyRecords, CurrencyWars, EndgameRecord
from .models.notes import Notes
from .models.profile import EndgameSummary, Profile, Section
from .models.progress import AchievementProgress, ExplorationProgress, Overview, Role
from .models.showcase import OwnedShowcase
from .parsers.characters import parse_owner_showcase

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
        cache: Optional scoped copied-value cache; default bounded in-memory cache.
        debug: Emit detailed safe events to the application's hoyo logger.
        max_retries: Maximum idempotent retries after the first HTTP attempt.
        asset_store: Optional preloaded metadata for matching image alternatives;
            native build parsing never downloads Enka metadata.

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
    ) -> None:
        self._credentials, self.game_uid = resolve_defaults(
            cookies, game_uid, env_file, uid_env_key="HSR_GAME_UID"
        )
        self.lang = Language.parse(lang)
        self.server = Server(server) if server is not None else Server.for_uid(self.game_uid)
        self.assets = asset_store if asset_store is not None else AssetStore()
        self._http = HttpClient(
            session=session, timeout=timeout, cache=cache, debug=debug, max_retries=max_retries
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
        self, model: type[Record], payload: dict[str, Any], endpoint: str, **extra: Any
    ) -> Record:
        self._http.event("parse.start", "hoyolab", endpoint)
        try:
            return model.model_validate(
                {**payload, **extra, "meta": ResponseMeta(provider="hoyolab", language=self.lang)}
            )
        except ValidationError:
            raise ResponseValidationError(
                "Unsupported HoYoLAB response schema.", endpoint=endpoint
            ) from None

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
        data = await self._api.fetch("note", self._identity(uid, private_cookies, server, "owner"))
        return self._parse(Notes, data, "note")

    async def fetch_showcase(
        self,
        uid: int | str,
        *,
        private_cookies: CookieInput,
        server: Server | str | None = None,
        asset_policy: AssetPolicy = AssetPolicy.STRICT,
    ) -> OwnedShowcase:
        """Fetch all detailed owner builds, including characters outside the public showcase.

        Args:
            uid: Owner game UID.
            private_cookies: Required per-call matching owner credentials.
            server: Optional explicit region.
            asset_policy: Strict required mappings or explicit best-effort unknown stats.
        Returns:
            OwnedShowcase containing shared Character models and native localized stats.
        Raises:
            MissingAssetError: A required semantic mapping is unavailable.
            RecordUnavailableError: Character details are not accessible to these cookies.
            APIError: Provider/network/schema failure; no public/Enka fallback occurs.
        """
        identity = self._identity(uid, private_cookies, server, "owner")
        data = await self._api.fetch("avatar/info", identity, {"need_wiki": "true"}, ttl=60)
        return parse_owner_showcase(data, identity.uid, self.lang, asset_policy, assets=self.assets)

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
            "achievement_info", self._identity(uid, private_cookies, server, "owner")
        )
        return self._parse(AchievementProgress, data, "achievement_info")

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
            "chest_info", self._identity(uid, private_cookies, server, "owner")
        )
        return self._parse(ExplorationProgress, data, "chest_info")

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
            await self._api.fetch("get_act_calender", identity, ttl=60),
            "get_act_calender",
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
        endpoint: str,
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
            Mode.MOC, "challenge", uid, schedule, need_all, private_cookies, server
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
            Mode.PURE_FICTION, "challenge_story", uid, schedule, need_all, private_cookies, server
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
            Mode.SHADOW, "challenge_boss", uid, schedule, need_all, private_cookies, server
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
            "challenge_peak", self._identity(uid, private_cookies, server), {"schedule_type": "1"}
        )
        return self._parse(AnomalyRecords, data, "challenge_peak")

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
        data = await self._api.fetch("grid_fight", self._identity(uid, private_cookies, server))
        return self._parse(CurrencyWars, data, "grid_fight")

    async def fetch_profile(
        self,
        uid: int | str,
        *,
        schedule: Schedule = Schedule.CURRENT,
        strict: bool = False,
        private_cookies: CookieInput | None = None,
        server: Server | str | None = None,
    ) -> Profile:
        """Compose public counts and concise mode summaries with explicit partial states.

        Args:
            uid: Required target UID.
            schedule: Current/previous MoC/PF/Shadow period; not a lifetime-history query.
            strict: Raise for any unavailable/failed mode instead of returning partial sections.
            private_cookies: Optional authentication override.
            server: Optional target region.
        Returns:
            Profile with independent typed sections; unavailable is never a zero clear.
        Raises:
            APIError: Core overview/authentication failure, or a section failure in strict mode.
        """
        identity = self._identity(uid, private_cookies, server)
        overview_data = await self._api.fetch("index", identity)
        try:
            overview = Overview.model_validate(overview_data["stats"])
        except (ValidationError, KeyError, TypeError):
            raise ResponseValidationError(
                "Unsupported public overview response.", endpoint="index"
            ) from None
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
        role = Role(uid=identity.uid, server=identity.server)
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
                if result.role is not None:
                    role = result.role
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
        return Profile(
            meta=ResponseMeta(provider="hoyolab", language=self.lang),
            role=role,
            overview=overview,
            moc=sections[0],
            pure_fiction=sections[1],
            shadow=sections[2],
            anomaly=sections[3],
            currency_wars=sections[4],
        )

    fetch_MOC = fetch_moc
    fetch_PF = fetch_pf
    fetch_CW = fetch_cw
