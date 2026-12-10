# Vendored source

The HSR subset in `src/hoyo/_vendor/enka_hsr/` was copied from enka-py 2.8.0,
installed distribution source, under GPL-3.0. Upstream: https://github.com/seriaati/enka-py.
This project is GPL-3.0-only. Original license text is retained in `licenses/`.

## Baseline SHA-256

- `enums/hsr.py`: `dc04505f891071b13409cd3aaf2f919e6034dc3c22da271140f4b8c7465e67ed`
- `constants/hsr.py`: `9cc777ba0e24f6e809df83e61a493478c23cf861bfae77cbb8031ff749132b60`
- `calc/hsr.py`: `db93825d6bcf2cb8c0228b6d8c2b99bef59dffe540e685e7c7e07ab9b353ceb1`
- `models/hsr/character.py`: `13337ec1681967479e93ec38cfbf77498aafbaaca505cf70cbad8e8e57e2efe6`
- `models/hsr/icon.py`: `c47c259a24e6d1dae20b96d3dc19b424c96b64193551ecc24790f77e6f50a83a`
- `models/hsr/player.py`: `b152274c72e9ec57ce3c5be7925062fba21edda21d97442b3bea1ebb8ac759f4`
- `clients/hsr.py` (selected enrichment methods): `7bdd672bb4950cea323991d548b22991db0510b877e4f154c650b5deab85ed9c`

## Local adaptations

Imports are local; no runtime `enka` dependency. Models support field-name input,
unknown ascension/stat types, icon sources, native HoYoLAB metadata and empty
relic stats. Validators copy input and preserve normalized round trips. Enrichment
is the selected HSR processing subset with stdlib logging and injected snapshots.
No backup providers or implicit network/file operations are included. Asset source
revisions and checksums are recorded in downloaded snapshots; data is not bundled.
Native main contributions retain the copied Enka base-stat keys; the five
crit/effect/break relic substat aliases use Enka's canonical substat keys.
Flat HP/ATK/DEF and their percentage contributions remain distinct.
Elation's base contribution key was added from the observed
metadata. Computed-field inputs are discarded before normalized round trips.
Character and light-cone models distinguish level-inferred ascension from
promotion values reported by Enka.

The December 2026 Enka review adds typed `enhancedId`, separately retained
trained trace levels and cumulative eidolon bonuses, repeat-safe enrichment,
HP/ATK/DEF/SPD base/added components, and additional-eidolon icon provenance.
The canonical planar slot names are PLANAR_SPHERE/LINK_ROPE; legacy enum aliases
retain their numeric values. Calculated displays follow the website's SPD
two-place rounding and single percentage truncation; native percentages and
numeric observations are preserved, with display-only SPD padding.
Cumulative E3/E5 Elation bonuses intentionally differ from the
captured website's last-key-wins merge, following the independently specified
rank additions instead. Base rank artwork remains aligned with the website.

Core metadata updates now adapt the modern EnkaNetwork/API-docs HSR files,
while five enka-py-assets text/icon tables remain supplemental. New snapshots
record source paths, revisions and normalization version; older normalized
snapshots and eleven-file asset directories remain readable. Installed enka
source and its baseline hashes above remain unchanged.

Native HoYoLAB adapters now resolve validated character/cone/stat labels with
native fallback, set identities and active equipped-set thresholds. Native
effective trace levels are not passed through another Enka rank calculation;
matching stage text is retained without choosing among distinct variants.
Additional native eidolons use the shared typed list while the original extra
field remains available. Unknown assist flags and unsupported placeholders stay
`None`. Native relic numeric precision, main-affix IDs and quality steps are not
reconstructed.

Reported roll counts include their initial contribution. Native preferred
selection and totals preserve empty custom choices and unknown counts; Enka
rolls join through available property metadata without positional assumptions.
Runtime display/upgrade helpers avoid duplicate serialized projections.
Character round/gacha/card purposes preserve original native URLs and existing
alternatives, including the legacy Yatta card host; they do not transform image
canvases or crops. Existing provider fields and aliases remain available, and a
stable semantic skill-role API is deferred.

Equipped set summaries separate cavern relics from planar ornaments by their
reported slot types. Matching planar sphere/rope pairs populate
`equipped_planar_sets` with a two-piece count and are excluded from
`equipped_relic_sets`. Single planar pieces do not produce a summary entry.
Both set-summary collections omit artwork: supplemental set-icon paths are not
served by the upstream CDN. This does not remove individual relic item images.
Round-avatar builders use the modern `AvatarRoundIcon/Avatar/` directory.
Unserved trace artwork remains provider data rather than an invented fallback.
