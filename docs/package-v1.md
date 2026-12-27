# Static hosting and package v1

Use [suite setup](../README.md#setup) first. The two apps can run on a plain
static server without a publication service. Use a clean Git revision for
handoffs. Keep build metadata and source files outside the web root.

## Local preview

Run `npm run dev` from the suite root. Follow the printed URL to browse the
suite. Use `npm run dev -- --app meteorshower` or `--app home` for a single
app at its normal route. Focused mode intentionally omits other routes.
All servers bind to loopback. Use `--port 8000` for a stable origin or
`--port 0` for a free port. Ctrl+C shuts the server down.

Development pages reload in place after changes to an app or its reviewed
identity. Directory notifications trigger a shared check for all tabs of the
affected app. A periodic scan catches missed events, including on mounted
filesystems. If watching stops, scans continue while pages are open.
Preview and static builds contain no refresh client.

Repair build errors and the next successful
edit reloads the page. Restart for changes to suite tools, registration or
options. Run `npm run build:native` after changing native inputs. The
[viewer guide](../apps/meteorshower/CONTRIBUTING.md#verifying-the-viewer)
explains compiler setup.

~~~sh
npm run dev -- --base /skysimulators/
npm run build -- --base /skysimulators/
npm run preview
~~~

Stop dev before continuing in the same terminal. Both dev and build accept
`--app` with `--base`. The default base is `/`. Use leading and trailing
slashes, ASCII letters, digits and `-._~` only within each path segment.
Never use a full URL, dot segment or encoded path. Mount the contents of
`.sky-build/public/` **once** at the configured base. Use a normal static
host with directory indexes, correct MIME types and no fallback rewrites.
For a focused build the entry remains at the app route. Use a full build
when testing cross-app navigation.

Preview reads the saved scope and verifies the output before serving. Restart
it after a rebuild. A failed rebuild leaves the previous files in place and
blocks preview until a successful build. Keep personal files out of
`.sky-build/`. If it is damaged, move the folder aside and rebuild.
Only `public/` is a site. Build metadata belongs outside the mount.

By default portable builds omit official social URLs, canonical links and
filing details and use the local source instructions. To set the home origin
and an exact source link for your own host, use a clean checkout and run

~~~sh
npm run build -- --base /labs/sky-1/ --origin https://example.org \
  --source-url "https://example.org/code/tree/$(git rev-parse HEAD)"
~~~

Supply your own reachable source and origin. An origin has a scheme, host and
optional port. Rebuild to change the base. Relative paths and the menu already
include the required routing. Preserve a shared view's query and fragment when
replacing its origin and base. Browser storage is per origin. Export a draft
as a full view link before changing hosts. Both apps read the `en` or `zh-CN`
preference in `meteor-planetarium-language`. Saved showers belong to Meteor.

## Package contract

Use the [home](../apps/home/docs/package.md#produce-and-verify) and
[Meteor](../apps/meteorshower/CONTRIBUTING.md#static-deployment) commands
to produce and verify independent directories. Each contains only
`public/` and its sibling `inventory.json`. Hash the canonical inventory
bytes with SHA-256 for the release ID. Use sorted ASCII JSON with unique
keys, no extra whitespace and no trailing newline. Digests are lowercase hex.

- `version` is the integer 1. The registered `target` is `website` for home
  or the simulator slug. `source` records `repository` (`local/<target>` for
  rehearsal), the 40-hex suite `commit` and `rights`, the SHA-256 of the
  app's `ASSETS.md` at that revision.
- `files` maps logical names to the finished relative `key`, byte `size`,
  `sha256` and sorted unique direct dependencies in `requires`. Every
  logical file is reachable from `index.html`. Identical bytes may share
  one physical key. `roots` maps optional data labels to immutable logical
  names and is empty for ordinary sites.
- Serve the entry as `index.html`. Keep immutable resources under
  `o/v1/<sha256>.<extension>` and interlinked HTML under
  `d/v1/<group>/<name>.html`. The group digest covers the canonical map
  from basename to content digest. Preserve bytes, including image alpha.
  Use correct MIME types including `application/wasm` and `text/javascript`.

## Independent hosting

Mount each simulator's `public/` at its [route](../tools/suite_routes.py).
For home mount only `index.html` at the root. Put the home objects under
`/site/` and copy the exact bytes at the inventory key for `simulators.v1.json`
to `/simulators.v1.json`. Revalidate mutable entries and the menu. Keep
immutable files for existing tabs. Missing assets must return 404.

The handoff uses root routes and the approved home origin. Portable output
cannot serve as a handoff. Use `--source-url` for a public Meteor package.
Supply a retrievable HTTPS
source tree ending in the exact full suite commit, including common tools,
inputs, instructions and notices. Check access as a signed-out visitor.
Local examples and source instructions alone do not establish public
release clearance. Review the scope of the software, artwork, fonts and
data terms separately, including permission for home and shared tools.
