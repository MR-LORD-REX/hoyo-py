"""Versioned, checksummed snapshots with an atomic single-file commit."""

from __future__ import annotations

import asyncio
import copy
import hashlib
import json
import os
import uuid
from datetime import UTC, datetime
from pathlib import Path
from time import perf_counter
from types import SimpleNamespace
from typing import Any, Literal

from platformdirs import user_cache_path
from pydantic import Field

from ....core.errors import AssetError, AssetUpdateError, HoyoError, MissingAssetError
from ....core.http import HttpClient
from ....core.locale import Language
from ....core.models import IconSources, Model

_PIZZA = "pizza-studio/EnkaDBGenerator"
_ENKA = "EnkaNetwork/API-docs"
_MAPS = "seriaati/enka-py-assets"
_PREFIX = "Sources/EnkaDBFiles/Resources/Specimen/HSR/"
SOURCES: dict[str, tuple[str, str, str]] = {
    "characters": (_PIZZA, "main", _PREFIX + "honker_characters.json"),
    "light_cone": (_PIZZA, "main", _PREFIX + "honker_weps.json"),
    "relic": (_PIZZA, "main", _PREFIX + "honker_relics.json"),
    "promotions": (_PIZZA, "main", _PREFIX + "honker_meta.json"),
    "avatars": (_PIZZA, "main", _PREFIX + "honker_avatars.json"),
    "eidolons": (_ENKA, "master", "store/hsr/ranks.json"),
    "skill": (_MAPS, "main", "data/hsr/skill.json"),
    "skill_tree": (_MAPS, "main", "data/hsr/skill_tree.json"),
    "property_config": (_MAPS, "main", "data/hsr/property_config.json"),
    "text_map": (_MAPS, "main", "data/hsr/hsr.json"),
    "relic_set": (_MAPS, "main", "data/hsr/relic_set.json"),
}


class AssetUpdateResult(Model):
    """Provenance for a successfully downloaded HSR metadata snapshot.

    Attributes:
        version: Short content version derived from the source repository revisions.
        files: Number of metadata tables included in the snapshot.
        path: Filesystem path of the committed snapshot file.
        updated_at: UTC time the snapshot was downloaded and committed.
        revisions: Source repository names mapped to the pinned commit SHA values.
    """

    version: str
    files: int
    path: Path
    updated_at: datetime
    revisions: dict[str, str] = Field(default_factory=dict)


class AssetLoadResult(Model):
    """Outcome of loading or refreshing the HSR metadata snapshot.

    Attributes:
        version: Version of the metadata tables now available in memory.
        source: Result of the load: memory, snapshot, download, or retained stale data.
        stale: Whether a failed refresh most recently left previously loaded tables in use.
        path: Snapshot file path when one exists; injected in-memory stores have no path.
    """

    version: str
    source: Literal["memory", "snapshot", "download", "stale"]
    stale: bool
    path: Path | None = None


def _digest(value: Any) -> str:
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()
    ).hexdigest()


class AssetStore:
    """Lazy metadata store. No reads/network happen during construction.

    Snapshot updates pin each source repository revision, validate checksums,
    and replace one file atomically. Failed updates retain the old snapshot.
    """

    def __init__(self, cache_dir: str | Path | None = None) -> None:
        self.path = (
            Path(cache_dir)
            if cache_dir is not None
            else user_cache_path("hoyo", appauthor=False) / "hsr"
        )
        self.version = "unloaded"
        self._stale = False
        self._snapshot_loaded = False
        self._tables: dict[str, dict[str, Any]] = {}
        self._native_icons: dict[tuple[str, str], str] = {}
        self._lock = asyncio.Lock()

    def image_sources(
        self,
        kind: Literal["relic", "stat", "trace", "eidolon"],
        identifier: str | int,
        *,
        hoyolab: str | None = None,
        enka: str | None = None,
        prefer: Literal["hoyolab", "enka"] = "hoyolab",
    ) -> IconSources:
        """Pair matching item/stat icons; native URLs are remembered only in memory.

        Native URLs must have been observed in a HoYoLAB response. Enka alternatives
        come from loaded metadata, so an unloaded or outdated store is harmless.
        Character portraits and light-cone artwork have different provider variants
        and are deliberately excluded from this mapping.
        """
        key = (kind, str(identifier))
        if hoyolab:
            self._native_icons[key] = hoyolab
        native = hoyolab or self._native_icons.get(key)
        if enka is None:
            table, field = {
                "relic": ("relic", "Icon"),
                "stat": ("property_config", None),
                "trace": ("skill_tree", "icon"),
                "eidolon": ("eidolons", "IconPath"),
            }[kind]
            entry = self._tables.get(table, {}).get(str(identifier))
            path = entry.get(field) if isinstance(entry, dict) else entry
            if isinstance(path, str) and path:
                relative = path.removeprefix("/ui/hsr/").lstrip("/")
                enka = "https://enka.network/ui/hsr/" + relative
        return IconSources(hoyolab=native, enka=enka, prefer=prefer)

    @classmethod
    def from_tables(
        cls, tables: dict[str, dict[str, Any]], *, version: str = "injected"
    ) -> AssetStore:
        """Create an offline store from copied tables for deterministic parsing/tests."""
        result = cls()
        result._tables = copy.deepcopy(tables)
        result.version = version
        return result

    @classmethod
    def from_directory(cls, path: str | Path) -> AssetStore:
        """Explicitly load the eleven individual Enka-compatible JSON files offline."""
        directory = Path(path)
        tables = {
            name: json.loads(
                (directory / ("text_map.json" if name == "text_map" else name + ".json")).read_text(
                    encoding="utf-8"
                )
            )
            for name in SOURCES
        }
        return cls.from_tables(tables, version="directory-" + _digest(tables)[:12])

    def lookup(self, table: str, identifier: str | int) -> Any:
        """Read one required entry, raising an actionable MissingAssetError."""
        try:
            return self._tables[table][str(identifier)]
        except KeyError:
            raise MissingAssetError(table, str(identifier), self.version) from None

    def table(self, name: str) -> dict[str, Any]:
        """Read a metadata table without network access."""
        try:
            return self._tables[name]
        except KeyError:
            raise MissingAssetError(name, "table", self.version) from None

    async def ensure(self, http: HttpClient) -> None:
        """Ensure tables are available, loading a snapshot or downloading as needed."""
        await self.load(http)

    async def load(
        self,
        http: HttpClient,
        *,
        refresh: bool = False,
        allow_stale: bool = True,
    ) -> AssetLoadResult:
        """Load metadata before serving traffic, optionally refreshing a valid snapshot.

        A failed refresh returns previously loaded tables when ``allow_stale`` is true.
        Invalid snapshots are never used as stale fallback data.

        Args:
            http: Client HTTP transport used to download missing or refreshed tables.
            refresh: Download a new snapshot even when tables are already available.
            allow_stale: Return previously loaded valid tables if a refresh fails.
        Returns:
            AssetLoadResult with the available snapshot version and freshness status.
        Raises:
            AssetUpdateError: No usable snapshot is available after a failed download,
                or stale fallback is disabled for a failed refresh.
            AssetError: An existing snapshot is corrupt or invalid.
        """
        started = perf_counter()
        async with self._lock:
            if self._tables and not refresh:
                source: Literal["memory", "stale"] = "stale" if self._stale else "memory"
                http.event(
                    "assets.load.stale" if self._stale else "assets.load.memory",
                    "assets",
                    "snapshot",
                    duration=perf_counter() - started,
                )
                return self._load_result(source)

            if not self._tables and await self._load_snapshot():
                if not refresh:
                    http.event(
                        "assets.load.snapshot",
                        "assets",
                        "snapshot",
                        duration=perf_counter() - started,
                    )
                    return self._load_result("snapshot")

            try:
                update = await self._download(http)
            except AssetUpdateError as error:
                if self._tables:
                    self._stale = True
                if self._tables and allow_stale:
                    http.event(
                        "assets.load.stale",
                        "assets",
                        "snapshot",
                        duration=perf_counter() - started,
                        error=type(error).__name__,
                    )
                    return self._load_result("stale")
                http.event(
                    "assets.load.error",
                    "assets",
                    "snapshot",
                    duration=perf_counter() - started,
                    error=type(error).__name__,
                )
                raise

            http.event(
                "assets.load.download",
                "assets",
                "snapshot",
                duration=perf_counter() - started,
            )
            return AssetLoadResult(
                version=update.version,
                source="download",
                stale=False,
                path=update.path,
            )

    async def _load_snapshot(self) -> bool:
        snapshot = self.path / "snapshot.json"
        if not snapshot.is_file():
            return False
        try:
            package = await asyncio.to_thread(
                lambda: json.loads(snapshot.read_text(encoding="utf-8"))
            )
            self._validate(package)
        except (OSError, ValueError, KeyError, TypeError) as error:
            raise AssetError("Asset snapshot is corrupt or invalid.") from error
        self._tables, self.version = package["tables"], package["version"]
        self._stale = False
        self._snapshot_loaded = True
        return True

    def _load_result(
        self, source: Literal["memory", "snapshot", "stale"]
    ) -> AssetLoadResult:
        snapshot = self.path / "snapshot.json"
        return AssetLoadResult(
            version=self.version,
            source=source,
            stale=source == "stale",
            path=snapshot if self._snapshot_loaded and snapshot.is_file() else None,
        )

    async def update(self, http: HttpClient, *, force: bool = False) -> AssetUpdateResult:
        """Download a complete revision-pinned snapshot; preserve old data on failure.

        Args:
            http: SDK HTTP transport, generally provided by EnkaHSRClient.
            force: Accepted for explicit refresh intent; updates always revalidate sources.
        """
        async with self._lock:
            try:
                return await self._download(http)
            except AssetUpdateError:
                if self._tables:
                    self._stale = True
                raise

    async def _download(self, http: HttpClient) -> AssetUpdateResult:
        started = perf_counter()
        http.event("assets.update.start", "assets")
        try:
            revisions: dict[str, str] = {}
            for repository, branch in sorted(
                {(repo, branch) for repo, branch, _ in SOURCES.values()}
            ):
                result = await http.get_json(
                    f"https://api.github.com/repos/{repository}/commits/{branch}",
                    provider="assets",
                    endpoint="revision",
                )
                revision = result.get("sha")
                if not isinstance(revision, str) or len(revision) != 40:
                    raise ValueError("Invalid source revision")
                revisions[repository] = revision

            async def download(
                name: str, source: tuple[str, str, str]
            ) -> tuple[str, dict[str, Any]]:
                repository, _, relative = source
                url = f"https://raw.githubusercontent.com/{repository}/{revisions[repository]}/{relative}"
                data = await http.get_json(url, provider="assets", endpoint=name)
                if not data:
                    raise ValueError("Empty asset table")
                return name, data

            tables = dict(
                await asyncio.gather(*(download(name, source) for name, source in SOURCES.items()))
            )
            updated = datetime.now(UTC)
            package: dict[str, Any] = {
                "schema_version": 1,
                "version": _digest(revisions)[:16],
                "revisions": revisions,
                "updated_at": updated.isoformat(),
                "tables": tables,
                "checksums": {name: _digest(table) for name, table in tables.items()},
            }
            self._validate(package)
            await asyncio.to_thread(self._write, package)
            self._tables, self.version = tables, package["version"]
            self._stale = False
            self._snapshot_loaded = True
            http.event(
                "assets.update.complete",
                "assets",
                duration=perf_counter() - started,
            )
            return AssetUpdateResult(
                version=self.version,
                files=len(tables),
                path=self.path / "snapshot.json",
                updated_at=updated,
                revisions=revisions,
            )
        except (HoyoError, OSError, ValueError, KeyError, TypeError) as error:
            http.event(
                "assets.update.error",
                "assets",
                duration=perf_counter() - started,
                error=type(error).__name__,
            )
            raise AssetUpdateError(
                "Asset update failed; previous snapshot has been preserved."
            ) from None

    @staticmethod
    def _validate(package: dict[str, Any]) -> None:
        if package["schema_version"] != 1 or not isinstance(package["version"], str):
            raise ValueError("Unsupported snapshot schema")
        for name in SOURCES:
            table = package["tables"][name]
            if (
                not isinstance(table, dict)
                or not table
                or _digest(table) != package["checksums"][name]
            ):
                raise ValueError("Invalid snapshot table/checksum")
        if any(language.value not in package["tables"]["text_map"] for language in Language):
            raise ValueError("Incomplete language coverage")

    def _write(self, package: dict[str, Any]) -> None:
        self.path.mkdir(parents=True, exist_ok=True)
        temporary = self.path / ("snapshot-" + uuid.uuid4().hex + ".tmp")
        try:
            with temporary.open("w", encoding="utf-8") as stream:
                json.dump(package, stream, ensure_ascii=False, separators=(",", ":"))
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, self.path / "snapshot.json")
        finally:
            temporary.unlink(missing_ok=True)

    def enka_view(self) -> SimpleNamespace:
        """Build the attribute view expected by the pinned calculation subset."""
        aliases = {
            "character_data": "characters",
            "light_cones_data": "light_cone",
            "relic_data": "relic",
            "meta_data": "promotions",
            "avatar_data": "avatars",
            "eidolon_data": "eidolons",
            "skill_data": "skill",
            "skill_tree_data": "skill_tree",
            "property_config_data": "property_config",
            "relic_set_data": "relic_set",
        }
        return SimpleNamespace(**{alias: self.table(table) for alias, table in aliases.items()})
