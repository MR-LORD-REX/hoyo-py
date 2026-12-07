# Enka HSR methods

`Hoyo.EnkaHSR` aliases `EnkaHSRClient`. It fetches public featured characters,
not all owned characters. No HoYoLAB cookie/environment fallback is used.
Both showcase providers return the [shared Character type](../models/characters.md).

::: hoyo.games.hsr.enka_client.EnkaHSRClient
    options:
      members: [__init__, close, fetch_showcase, update_assets]

::: hoyo.games.hsr.assets.store.AssetStore
    options:
      members: [__init__, from_tables, from_directory, lookup, table, image_sources]

::: hoyo.games.hsr.assets.store.AssetUpdateResult
