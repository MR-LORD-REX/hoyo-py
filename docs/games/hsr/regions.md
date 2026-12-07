# HSR regions

`Server` accepts renderer-compatible names from `hsr_cards`:
`prod_official_asia`, `prod_official_usa`, `prod_official_eur`,
`prod_official_eu`, `prod_official_cn`, and `prod_official_sea`.

UID inference follows the same mapping: prefixes `1`/`8` map to Asia,
`6` to USA, and `7` to Europe. Prefix `5` raises `UnsupportedRegionError`
because HK/TW is not supported. Other UID formats require an explicit server.

These names preserve the renderer contract; they do not route to a separate
mainland service or imply every alias was tested against a live regional API.
The provider uses the international HoYoLAB service.

Pass a server to the client for its default account or override it per method.
An unrelated public target never inherits the general account's inferred region.
See the [Server enum](api/enums.md) and [client parameters](api/hoyolab.md).
