# HSR assets and image variants

## Metadata lifecycle

`AssetStore` loads lazily. Enka player fetches and detailed HoYoLAB builds with
equipped light cones or characters at ascension breakpoints load a cached
snapshot or download eleven metadata JSON tables. Updates resolve source repositories
to commit SHAs, download those revisions, check structure/coverage and write
checksums. One snapshot file is committed with an atomic replace. A failed
update leaves the previous snapshot intact.

```python
from hoyo import AssetStore, Hoyo


async def preload() -> None:
    async with Hoyo.EnkaHSR(asset_store=AssetStore(".cache/hsr")) as client:
        loaded = await client.load_assets()
        print(loaded.version, loaded.source, loaded.stale)
```

The platform cache is used by default. Call `load_assets()` during startup to
move a cold download out of the first user request. `refresh=True` requests a
new revision-pinned snapshot. With `allow_stale=True` (the default), a failed
refresh returns the previously validated snapshot with `stale=True`; an invalid
snapshot is never used as fallback. `EnkaHSRClient.update_assets()` remains
available for explicit updates. Use
`load_assets(refresh=True, allow_stale=False)` to raise when the requested
refresh fails. A new character absent from a
snapshot raises `MissingAssetError` with the table/key/version and update
guidance. There is no silent provider fallback.

For deterministic offline work, inject `AssetStore.from_tables(...)` or
explicitly load an existing eleven-file directory with
`AssetStore.from_directory(...)`. The updater's source declarations are in
`hoyo.games.hsr.assets.store.SOURCES`. Snapshots retain source revisions.

Owner HoYoLAB builds retain native character names, displayed stats and URLs.
Their isolated light-cone HP/ATK/DEF, cone path and boundary ascension matching
use the shared game metadata.
Metadata loading failures raise `AssetError` in strict mode; `BEST_EFFORT`
keeps the native build and reports missing enrichment. Already loaded metadata
is reused between calls. A reviewed built-in property/path mapping supplies
semantic enums. Unknown properties raise in strict mode; `BEST_EFFORT` preserves
them as `hoyolab:<id>` and reports an issue. Unknown paths/elements still require
a mapping update. See [equipment precision](models/characters.md#precision-and-equipment)
for promotion matching and unresolved phases.

## Partial data

`AssetPolicy.STRICT` is the default. `BEST_EFFORT` permits missing Enka enrichment
and marks `character.issues`, `character.missing_fields` and `result.meta.issues`.
It does not invent equipment stats, exact relic rolls or missing localized
metadata. Partial characters may be unusable for calculations until refreshed.

## Image sources

`IconSources` contains `hoyolab`, `enka`, `prefer` and `preferred_url`. A source
URL is metadata, not proof that the image server is currently reachable.
The SDK does not download images or probe alternate hosts during a fetch.

Relic item icons, stat symbols, trace symbols and eidolon symbols can pair by
stable IDs. A shared `AssetStore` remembers observed native URLs **in memory**
and supplies Enka paths from loaded metadata:

```python
from hoyo import AssetStore, Credentials, Hoyo


async def compare(general: Credentials, owner: Credentials) -> None:
    assets = AssetStore.from_directory("path/to/existing/hsr/assets")
    async with Hoyo.HSR(general, asset_store=assets) as hoyolab:
        owned = await hoyolab.fetch_characters("800000001", private_cookies=owner)
        print(owned.characters[0].relics[0].icon_sources.preferred_url)
    async with Hoyo.EnkaHSR(asset_store=assets) as enka:
        public = await enka.fetch_characters("800000002")
        print(public.characters[0].relics[0].icon_sources)
```

Without a native observation, Enka results leave `hoyolab=None`; hashed CDN URLs
are never guessed. Without loaded metadata, native results retain native URLs.

Character round icons, gacha artwork, native avatar thumbnails and native
portraits are different variants and stay under distinct `character.icons`
keys. Similarly, a native light-cone item icon is not Enka's full-size light-cone
figure: `light_cone.icon_sources` describes the native item variant, while
`light_cone.icon.image` is the Enka figure helper. Legacy `.card`/`.item`
helpers point to Project Yatta and are not mislabeled as Enka alternatives.
