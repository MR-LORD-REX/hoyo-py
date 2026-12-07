# Languages and names

`lang` accepts `Language` or a supported language/HoYoLAB locale code. The
supported keys are `en`, `ru`, `vi`, `th`, `pt`, `ko`, `ja`, `id`, `fr`, `es`,
`de`, `zh-tw`, and `zh-cn`. Examples: `en-us` resolves to `en`, and `ja-jp`
resolves to `ja`. Unsupported codes raise `ConfigurationError`.

HoYoLAB calls carry `x-rpc-language`. Names and descriptions are parsed directly
from localized responses. A game parser does not need Enka's text map to use
native names. Check the [game reference](../games/index.md) for provider and
metadata coverage as additional games are introduced.

HSR Enka builds use the selected language from the cached 13-language text map.
The HSR asset updater verifies all supported languages are present. Required
missing metadata fails explicitly by default; see [HSR assets](../games/hsr/assets.md).

HoYoLAB names cover the entries returned for the authenticated account; they
do not establish a complete downloadable multilingual game catalog. Missing
names are not silently translated or fabricated.

HSR numeric display values retain `raw_value`; percentage values normalize
to ratios (`6.4%` becomes `0.064`). Both decimal commas and decimal points are
handled. Unix timestamps become timezone-aware UTC instants. Calendar
available/upcoming projections use the provider's `server_time`, not the local
machine's clock. Record `GameTime` components have no advertised timezone and
therefore stay structured components rather than guessed UTC dates.
