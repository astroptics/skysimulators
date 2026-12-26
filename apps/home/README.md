# Sky Simulators website

This app owns the bilingual [homepage and catalogue](docs/home.md).
The [identity guide](../../docs/identity.md) covers family artwork, the offline
comparison board and [asset provenance](ASSETS.md).

Read the [agent guide](AGENTS.md). Run commands from `apps/home`.
Run the offline checks with Python 3.10 or newer. No sibling repository,
credentials or network connection is required.

```sh
python3 -B ../../tools/check_guides.py
python3 -B ../../tools/check_identity.py
python3 -B -m unittest discover -s tools -v
```

## Release package

Follow the [standalone package and navigation checks](docs/package.md)
before handing a verified directory to delivery. Keep mock apps private.

## Local preview

From the suite root run `npm run dev -- --app home` for a focused page or
`npm run dev` for [combined navigation](../../docs/package-v1.md#local-preview).
The browser reloads on edits. No simulator is prepared for home-only work.

## Visitor contract

- The home page lives at `/`. An app owns its route and share links.
  Meteor Shower Simulator reserves `/meteorshower/`.
- The catalogue lists verified apps by permanent slug, labels in English
  and Simplified Chinese, and display order. The builder shows an introduction for one app and
  a responsive launcher for two or more. Listing grants no deployment rights.
- When a second app exists, a simulator may discover siblings on demand.
  A stale or unavailable catalogue must leave each app usable. Keep a
  direct home link. Never fetch an app's executable code from the catalogue.
- Test direct navigation, back navigation, shared links and keyboard and
  touch input in both languages and orientations. Include small phones
  and desktop. Verify each public route before publishing its listing.
