# Homepage

The [visitor contract](../README.md#visitor-contract) assigns the home page to
`/`. [Build the preview](../README.md#local-preview) from `apps/home`.
The result is a static design preview. Follow the [package guide](package.md)
for a release and the separate two-app rehearsal.

## Edit content

Edit [catalogue.json](../home/catalogue.json) in display order. Supply a page
description and short descriptions for each listed app in both languages.
Use plain text. A newline can mark a natural sentence break. Keep the call
to action short and let the app name distinguish links for screen readers.

1. Verify the stable route and review the app's [reviewed identity](../../../docs/identity.md).
   Only add a listing for an approved app. The builder never scans for new apps.
2. Add a record with a lowercase permanent `slug`, `en` and `zh-CN`.
   Its link goes to `<slug>/`. The builder takes the bilingual names, artwork
   and accent from the shared identity. Include the [short label](#launcher-labels).
   Keep drafts and test apps private.
3. Leave `filing` set to `null` until the owner supplies the verified ICP
   number. Setting it adds a footer link to the filing lookup. Review the
   displayed number and link before any public release.
4. Run the checks in the [project guide](../README.md) and inspect the preview.
   Verify the canonical URL and social image address against the intended
   release. They are metadata only. The preview makes no request to that host.

## About Sky Simulators

Edit [about.json](../home/about.json) to add or reorder sections independently
of the catalogue. Each section has one or more paragraphs and an optional
heading. For example, append this object to the list.

```json
{
  "heading": {"en": "Observing tips", "zh-CN": "观测建议"},
  "paragraphs": [
    {"en": "Choose a location with an open view of the sky.", "zh-CN": "选择视野开阔的观测地点。"}
  ]
}
```

Each heading and paragraph requires nonempty plain text in both languages.
The builder escapes the text and embeds both versions in one native dialog.
Only the selected translation takes up space. Introduce the project’s goal of
photorealistic simulation in the first section. Add topics shared across
simulators as separate sections. Keep examples, model details and credits
for a specific app in that simulator.
Opening About requires no additional requests.

The language button switches directly and names the destination language.
The adjacent information button opens About. Both keep the same position
when languages switch. The dialog title and close control stay visible while
the reading area scrolls. Check that area with many sections, long words and
enlarged text. Short content should size the dialog to fit. Test Tab,
keyboard scrolling, Escape, the close button and backdrop taps. Confirm focus
returns to the information button, the page stays in place and reopening
starts at the beginning. Check for a visible focus ring
on Close and About after keyboard navigation, and no lingering ring after a
tap or click. Test switching input methods while the dialog is open.

## Launcher labels

With one entry the page shows the full name, description and one launch link.
With two or more, each icon and short name form one link. Keep the full name
as accessible text. Follow catalogue order for both reading and tabbing.
The builder selects the layout once. Rebuilding with one remaining entry
restores its introduction without a feature flag or client-side fetch.

Keep website lettering in `home/labels/<slug>.svg`. Follow the
[family typography](../../../docs/identity.md#draw-a-recognizable-family) and the two
outlined symbols from the wordmark format. The [Meteor label](../home/labels/meteorshower.svg)
uses the original outlines for “Meteor Shower” and “流星雨”. Review the short
names alongside the full names when a listing or its artwork changes.
Keep the five-file simulator identity unchanged. Check the launcher's longest
label in both languages at phone size.

## How the page loads

[build_home.py](../tools/build_home.py) combines the [template](../home/index.html),
[styles](../home/home.css), [header behavior](../home/header.js) and reviewed
inline SVG. Each drawing gets its own identifiers so paint and lettering
references stay local. The outlined names have text equivalents. Both
translations size the same grid cell, with only the active text exposed.

An explicit language choice uses the same origin's existing
`meteor-planetarium-language` preference (`en` or `zh-CN`). Otherwise the
browser language selects Chinese or defaults to English. Storage is optional.
Back navigation honors a change in the simulator. With scripts disabled the
English page and ordinary links still work.

A dark CSS gradient provides the background. The page needs no backdrop
image, remote font, app bundle or catalogue request. The 1200 × 630
[social preview](../home/preview.png) uses the same surface with the bilingual
parent identity. Refresh it when the parent artwork or background changes.

## Browser review

- Check portrait and landscape around 300 × 550 and 600 × 300, phone safe
  areas, tablets, desktop and wide screens. Check either side of the short
  layout breakpoints. Toggle languages and watch for layout shifts. Increase
  text size to 200% and confirm vertical scrolling keeps all links in reach.
- Use a private copy for growth tests. Check one through eight listings,
  then more than eight, with and without the optional footer. Narrow portrait
  layouts stack a pair and use two columns for larger sets. Wide layouts
  use up to four columns and center incomplete rows. Check five and six
  entries in three columns on desktop.
- Tab through language and About, one link per app and the optional footer.
  Check visible focus, Enter, touch, reduced motion, contrast mode, heading
  order and the spoken names of all controls.
  Repeat with blocked images and blocked storage. Check the English fallback
  with scripting off.
- With a separately verified app mounted at its route on the same local
  origin, open it in both languages, use Back and follow a direct shared
  link. No simulator assets should be requested before navigation. Keep
  screenshots and local acceptance evidence outside the repository.
