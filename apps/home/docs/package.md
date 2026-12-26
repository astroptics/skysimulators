# Website handoff and navigation

Run from `apps/home` in a clean suite checkout with the [offline checks](../README.md)
passing. Follow the [package contract](../../../docs/package-v1.md)
and [identity review](../../../docs/identity.md). Record the full suite revision.

## Produce and verify

Use a new directory outside the checkout. Both commands work offline.

~~~sh
out="$(mktemp -d)"
python3 -B tools/package_site.py build "$out/website-package"
python3 -B tools/package_site.py verify "$out/website-package"
~~~

Compare both printed release IDs with a rebuild from the reviewed commit.
The ID covers the canonical v1 inventory, including the commit, the digest of
the [asset provenance](../ASSETS.md) and the full file graph.
The verifier regenerates every expected byte. Delivery independently validates
the directory, registered routes and serving profiles. Never serve the inventory.

The home entry mounts at the root and the immutable objects mount under
/site/. The menu is a direct release dependency. Delivery also serves its
exact bytes at /simulators.v1.json. Use the [preview](../README.md#local-preview)
for design work. Opening a raw handoff as a site bypasses the mount rules.

## Navigation contract

Build the page and v1 menu together from the [same list](home.md). The
menu contains an integer version of 1 and a simulators array in display order.
Every item contains only slug, url, en and zh-CN. The URL is the root-relative
permanent route with a trailing slash. Names are plain text. The menu carries
no markup, artwork, executable code or simulator state.

Keep ordinary links and inline identity in the home page. Defer the viewer
switcher until a second real app exists. A future reader should open on
demand with a working link home already present. Validate the version,
unique slugs, labels and exact same-origin routes before creating links.
Keep the fallback on failure or timeout. Never gate startup on this request.
For an incompatible contract use a new versioned address and keep older
readers working.

## Private acceptance drill

1. Verify the real simulator first. In a disposable suite copy only,
   add a registered test entry with its own identity and short label.
   Rebuild and verify the package. Do not ship the test listing or reader.
2. Exercise both languages and orientations in a browser on one loopback
   origin. Try direct links, Back, a slow or blocked menu, stale responses
   and a missing menu. Check requests before opening the reader. Test an
   independent identity revision and restore it. Compare Meteor bytes.
3. Use a separate loopback origin for the old viewer. Preserve path, query
   and full fragment on transfer. Export a resumed custom shower with its
   view link. Confirm both the transferred view and any existing destination
   draft survive. Browser storage stays with its origin.
4. Withdraw the listing, keep old links working and check that rollback
   cannot reintroduce it. Recreate the app before restoring the home on an
   empty origin. Retain evidence and recovery bytes privately.
