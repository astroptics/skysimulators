# Sky Simulators visual identity · identity/v1

Use this guide when adding an app, changing an icon or reviewing a color.
Revision 5 is the approved visual direction. Artwork and palette choices may
evolve individually. A style or format change that breaks existing consumers
needs a new protocol and a migration example before adoption.

## Start with a comparison

Run these commands from the suite root with Python 3.10 or newer.

```sh
python3 -B tools/check_identity.py
out="$(mktemp -d)"
python3 -B tools/check_identity.py --proof "$out/review.html"
# Optional comparison with a private candidate directory
python3 -B tools/check_identity.py --study /path/to/candidate --proof "$out/comparison.html"
python3 -B -m unittest discover -s tools -v
```

Open the generated HTML locally at 100%. The board embeds its own assets.
Switch between English and Simplified Chinese, light and dark surfaces,
26, 28 and 36 px headers and the optional 180 px view. Inspect both tab sizes.
Repeat `--study` for additional candidates. Use a separate output file
outside the checkout. Keep studies, comparisons and evidence private.

## Draw a recognizable family

1. Pick one physical cue that survives reduction. Check it against observations
   or reference photography and record what you simplified and where your
   evidence came from. Draw original geometry. Document the terms for any
   reused artwork. For example, a comet can distinguish a straight blue ion
   tail from a broad curved dust tail. Keep a primary rainbow narrow enough
   to leave room for a faint reversed secondary.
2. Sketch the silhouette on a transparent 128 × 128 square. Compare perceived
   size, center of mass and breathing room against the two references below.
   Leave space for tapered ends and fine light. A shape can approach an edge
   if it fades there. Avoid clipping, a generic tile or a stock glow.
3. Add a few directional gradients with light cores and subdued edges.
   Let real colors explain the phenomenon. One accent identifies the app,
   even when the artwork needs several hues. Test recognition in grayscale.
4. Redraw details for tabs. Broaden tiny features, simplify overlapping shapes
   and remove detail that turns to noise. Inspect 16 and 32 px independently
   on light and dark browser chrome. Verify the master at 128 and the home
   screen export at 180. Keep a dark shadow behind lettering over bright sky.
5. Compare both languages in the actual header. Use uppercase Oswald 535
   with 0.020 em tracking and ZCOOL QingKe HuangYou regular at about
   0.07 em tracking. Balance cap height against the visual weight of Chinese
   characters. Preserve the aspect ratio, real accessible text and spacing
   from controls. A separate compact wordmark can serve narrow layouts.

[Sky Simulators](../packages/identity/sky-simulators/mark.svg) frames a single star
above a curved horizon. A small time slider follows the horizon. The
[tab](../packages/identity/sky-simulators/favicon.svg) widens the strokes and removes
the glow around the star. [Meteor](../packages/identity/meteorshower/mark.svg)
uses three main streaks and two fainter trails diverging from one apparent
radiant. Decorative stars obscure that geometry. Its
[tab](../packages/identity/meteorshower/favicon.svg) widens streaks and
drops interior glints. Silver and mint are the current reference accents.

## Applying color

Compare each accent against the family. Keep brand, foreground on accent,
tints, editing, warnings, data series and sky annotations independently
addressable. Shared palette values are fine. A brand change must preserve
the meaning of a peak, chart, legend, warning or physical rendering. Never
rely on hue alone to indicate state. The checker requires at least 4.5 to 1
contrast for accent text against the reference surface #101416. Check real
controls, focus and text on fills separately. Exercise daylight and dark skies.

## Ownership and review

The suite owns the [parent](../packages/identity/sky-simulators/identity.json).
Each app has a single reviewed directory under `packages/identity/<slug>/`.
Use [Meteor](../packages/identity/meteorshower/identity.json)
as a working example. An app with a different engine or no engine can use
the same five files.

| File | Contract |
| --- | --- |
| `identity.json` | Full names under `en` and `zh-CN`, plus uppercase `accent` in #RRGGBB. |
| `mark.svg` | Transparent 128 px master with viewBox 0 0 128 128. |
| `favicon.svg` | Independently drawn 16 px variant on the same coordinate system. |
| `touch.png` | 180 × 180 export of the master. |
| `wordmarks.svg` | Outlined SVG defs containing wordmark-en and wordmark-zh symbols with positive view boxes. |

Use local, uniquely named paint and symbol references. Avoid external fonts,
images, stylesheets, scripts or animation. Isolate SVG images or namespace
every ID and reference when combining marks in a document. Keep critical
art and wordmarks embedded once, reuse them with local fragments and include
accent values in local CSS. First paint must work with subresources held back.
Only browser tab and home screen icons can require separate branding requests.
Measure first paint, readiness and compressed bytes against the prior build.

Run `--study` on an external candidate and compare it with the current
family. Record the reason, provenance, before and after proofs and test
results. After approval, change the five files and [review digest](../packages/identity/review.json)
in one review. The digest is SHA-256 of the concatenated binary SHA-256
digests in table order. Recheck from a clean checkout. Restore files and
digest together when rolling back.

Home owns its [short labels](../apps/home/docs/home.md#launcher-labels).
The [route map](../tools/suite_routes.py) registers apps separately from
public listing. Both consumers embed reviewed bytes at build time, so
already released versions stay self-contained. Keep the [home asset record](../apps/home/ASSETS.md) and [Meteor record](../apps/meteorshower/ASSETS.md)
current when changing sources.
