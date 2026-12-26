# Meteor identity · identity/v1

The [family protocol](../../../docs/identity.md) covers shared artwork
and review. Meteor's [names and accent](../../../packages/identity/meteorshower/identity.json),
master, wordmarks and two icons share one reviewed directory. Both apps
read it at build time. The [viewer adapter](../tools/branding.py) fills
[base CSS](../site/entry/base.css) and the HTML templates. The permanent
catalogue key is `meteorshower`.

## Drawing and color

Revision 5 has five tapered paths diverging from one apparent radiant.
Keep two secondary trails faint, the leading ends luminous and the sky clear
of decorative stars. Preserve the transparent 128-unit square, optical margins
and a recognizable fan against both bright and dark skies. The 16 px favicon
widens the trails and omits interior glints. Check it at 16 and 32 px.
Regenerate the 180 px PNG from the full master on a transparent canvas with
`@resvg/resvg-js` 2.6.2 using `fitTo: {mode: 'width', value: 180}` and
`render().asPng()`. This is an artwork export step outside the app build.

Use the [documented fonts and spacing](../ASSETS.md) for English, compact
English and Simplified Chinese. Preserve the real accessible names, aspect
ratios and header spacing. The [packager](../tools/package-site.py) inlines
the lettering and a single master symbol for both splash and viewer. Reserve
the `meteor-` prefix for the mark's paint IDs. Only the tab and home icons
are separate files. Keep first paint independent of requests for artwork,
fonts, scripts, styles and the catalogue.

Mint (#A9CABE) is the current brand accent. The builder sets `--accent-rgb` from the reviewed accent. Leave the mint swatch used by the third peak, activity curve,
observing window and sky guides intact unless those roles receive their own
review. Keep edited values, site changes and warnings distinct from branding.
Check both text on dark panels and controls on accent fills. Scientific colors
belong to their models.

## Review

1. Record the visual reason, physical cue and provenance. Review the previous
   and candidate icons, the 26–36 px headers and both splash translations at
   300 × 550, 600 × 300 and larger sizes. Include a bright sky, dark sky,
   edited controls and the three-peak 2009 Perseids. Update the accent check
   only for an approved change.
2. Follow the [generation and checks](../CONTRIBUTING.md#generated-files).
   Run `python3 -B tools/check.py --browser`. Check blocked first paint,
   packaged icon links, cold and warm startup, requests, panning and memory.
3. Review the homepage and viewer together. Keep the five files and
   the family digest in the same change. Restore them together on rollback.
