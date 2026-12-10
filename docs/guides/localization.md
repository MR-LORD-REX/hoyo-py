# Languages and names

`lang` accepts `Language` or a supported language/HoYoLAB locale code. The
supported keys are `en`, `ru`, `vi`, `th`, `pt`, `ko`, `ja`, `id`, `fr`, `es`,
`de`, `zh-tw`, and `zh-cn`. Examples: `en-us` resolves to `en`, and `ja-jp`
resolves to `ja`. Unsupported codes raise `ConfigurationError`.

HoYoLAB calls carry `x-rpc-language`. Native names and descriptions remain
available from localized responses. Detailed HSR character, light-cone and stat
labels prefer validated labels in the selected metadata language when loaded,
and fall back to native labels when unavailable or unresolved. An overridden
native label is retained in `native_name`; no translation is invented.
Check the [game reference](../games/index.md) for provider and
metadata coverage as additional games are introduced.

For example, `Hoyo.HSR(lang="ja")` sends `x-rpc-language: ja-jp`. HSR character,
light-cone and stat labels use the rules above. Relic item and eidolon labels
remain native, while set names resolve through item/set IDs and the requested
language map. Native trace names and descriptions remain in
`trace.skill_stages` under `name` and `desc`. The flat `trace.name` and
`trace.description` are filled when effective-level stages agree; distinct
variants remain in the stages without choosing one arbitrarily.
The response cache includes the request language, keeping localized results
separate between clients using different languages.

HSR Enka builds use the selected language from the cached 13-language text map.
`Hoyo.EnkaHSR(lang="ja")` resolves IDs through game metadata, then looks up
the corresponding name hashes in the Japanese section of that text map.
The HSR asset updater verifies all supported languages are present. Required
missing metadata fails explicitly by default; see [HSR assets](../games/hsr/assets.md).

HoYoLAB names cover the entries returned for the authenticated account; they
do not establish a complete downloadable multilingual game catalog. Missing
names are not silently translated or fabricated.

Recorded HoYoLAB localization fixtures verify parsing across the supported
languages; they are not loaded as runtime translation maps.

HSR numeric display values retain `raw_value`; percentage values normalize
to ratios (`6.4%` becomes `0.064`). Both decimal commas and decimal points are
handled. `formatted_value` pads SPD fields to two places (`9` becomes `9.00`)
without modifying their raw text or inferring fractional data. Other native
display precision is preserved. Unix timestamps become timezone-aware UTC instants. Calendar
available/upcoming projections use the provider's `server_time`, not the local
machine's clock. Record `GameTime` components have no advertised timezone and
therefore stay structured components rather than guessed UTC dates.
