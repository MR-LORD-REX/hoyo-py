# Languages and names

`lang` accepts `Language` or a supported language/HoYoLAB locale code. The
supported keys are `en`, `ru`, `vi`, `th`, `pt`, `ko`, `ja`, `id`, `fr`, `es`,
`de`, `zh-tw`, and `zh-cn`. Examples: `en-us` resolves to `en`, and `ja-jp`
resolves to `ja`. Unsupported codes raise `ConfigurationError`.

HoYoLAB calls carry `x-rpc-language`. Names, descriptions, property labels,
calendar labels and owner character equipment are parsed directly from that
localized response. Native names do not require Enka's text map.

Enka builds use the selected language from the cached 13-language text map.
The asset updater verifies all supported languages are present. Required
missing metadata fails explicitly by default; see [Assets](assets.md).

The fixture capture also writes `tests/fixtures/hsr/locales/*.json` containing
HoYoLAB names and property labels observed in the authenticated owner's roster.
Its declared coverage is `observed_owner_roster`: HoYoLAB's character endpoint
does not establish a complete downloadable multilingual game catalog. These
maps are research fixtures, not a promised full-catalog runtime API. No absent
name is silently translated or fabricated.

Numeric native display values retain `raw_value`; percentage values normalize
to ratios (`6.4%` becomes `0.064`). Both decimal commas and decimal points are
handled. Unix timestamps become timezone-aware UTC instants. Calendar
available/upcoming projections use the provider's `server_time`, not the local
machine's clock. Record `GameTime` components have no advertised timezone and
therefore stay structured components rather than guessed UTC dates.
