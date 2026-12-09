# HSR regions

The HSR clients use the international HoYoLAB service. `Server` accepts the
renderer-compatible values below. UID inference recognizes only the first
three mappings; the other values must be selected explicitly.

| Value | Enum | UID inference |
| --- | --- | --- |
| `prod_official_asia` | `Server.ASIA` | Prefixes `1` and `8` |
| `prod_official_usa` | `Server.USA` | Prefix `6` |
| `prod_official_eur` | `Server.EUROPE` | Prefix `7` |
| `prod_official_eu` | `Server.EUROPE_ALIAS` | Explicit selection |
| `prod_official_cn` | `Server.CHINA` | Explicit selection |
| `prod_official_sea` | `Server.SEA` | Explicit selection |

Prefix `5` is rejected during UID inference because HK/TW is unsupported.
Other UID formats that do not match the mappings above require an explicit
server. These names preserve the renderer contract; they do not route to a
separate mainland service or imply every value has been tested against a live
regional API.

Pass a server to the client for its default account or override it per method.
An unrelated public target never inherits the general account's inferred region.
See the [Server enum](api/enums.md) and [client parameters](api/hoyolab.md).
