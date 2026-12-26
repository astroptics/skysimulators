# Sky Simulators

Explore celestial events in English and Simplified Chinese.

## Setup

Use Git, Node.js 24 with npm, Python 3.10+ and a WebGL 2 browser with
renderable half-float color buffers. From a fresh checkout on macOS or Linux run

~~~sh
npm ci
npm run dev
~~~

Open the printed loopback URL. The homepage and each simulator build on first
visit. Web edits reload the affected page at the same address. No credentials,
native compiler, separate repository or external data are needed after install.

| App | Route | Local instructions |
| --- | --- | --- |
| Home | `/` | [Build and preview](apps/home/README.md#local-preview) |
| Meteor Shower Simulator | `/meteorshower/` | [Run the viewer](apps/meteorshower/README.md#run) |

See [development and static hosting](docs/package-v1.md#local-preview)
for focused work, alternate base paths, automatic refresh and independent hosting.
Run `npm run build` then `npm run preview` to test a portable production build.

## Verification

Run these commands from the suite root. App guides describe targeted checks.

- `npm test` checks guides, routes, identities, packages and numerical models.
  Install a C compiler available as `cc` and the zlib headers and library.
- `npm run build:native` regenerates the bundled viewer and worker kernels
  with Emscripten 4.0.22. Use it after native changes. The build record
  guards against stale binaries during preview and packaging.
- `npm run test:full` adds a clean native rebuild, a byte comparison and
  isolated Chrome or Chromium checks including navigation, release and WebGL.
  Set `CHROME_BIN` if browser discovery fails. See the [native and browser guide](apps/meteorshower/CONTRIBUTING.md#verifying-the-viewer).

See the [contributor guide](AGENTS.md), [work guide](docs/work/README.md),
[identity protocol](docs/identity.md) and [independent hosting guide](docs/package-v1.md).
Preserve the [Meteor software license](apps/meteorshower/LICENSE),
[asset terms](apps/meteorshower/ASSETS.md) and [home provenance](apps/home/ASSETS.md).
Review the rights for each component before redistributing it.

## Contributing

Open a pull request against `main`. The owner merges after the branch is
up to date, conversations are resolved and the required `check` job passes.
Verify the separate push check on the merged commit before starting dependent work.
