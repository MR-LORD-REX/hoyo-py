# Enka HSR methods

`Hoyo.EnkaHSR` aliases `EnkaHSRClient`. It fetches public featured characters,
not all owned characters. No HoYoLAB cookie/environment fallback is used.
Both showcase providers return the [shared Character type](../models/characters.md).

`fetch_profile` returns player information and compact featured characters.
Choose an entry's `id` for `fetch_character(uid, character_id)`, or use
`fetch_characters` for all detailed featured builds. All three methods reuse
the same cached upstream response. `verify_uid` returns only player information
and a success status; it does not calculate character stats.

See [profiles and verification](../models/profile.md) for response fields and
the distinction between a missing UID and an operational API failure.

::: hoyo.games.hsr.enka_client.EnkaHSRClient
    options:
      members: [__init__, close, load_assets, fetch_profile, fetch_character, fetch_characters, verify_uid, update_assets]

::: hoyo.games.hsr.assets.store.AssetStore
    options:
      members: [__init__, from_tables, from_directory, lookup, table, image_sources]

::: hoyo.games.hsr.assets.store.AssetUpdateResult

::: hoyo.games.hsr.assets.store.AssetLoadResult
