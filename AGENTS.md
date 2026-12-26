# Sky Simulators contributor guide

Start with the [overview](README.md) and [work guide](docs/work/README.md).
Use [setup and verification](README.md#verification) from the root. For
targeted checks, use the app directory and its guide.

- [Home](apps/home/AGENTS.md) owns catalogue order, descriptions, short
  labels and the bilingual homepage.
- [Meteor Shower Simulator](apps/meteorshower/AGENTS.md) owns its viewer,
  models, native build, asset terms and scientific tests.
- [Identity](docs/identity.md) owns approved names, accents and artwork.
  Change the five files and review digest together. Verify both consumers.
- [Routes](tools/suite_routes.py) register app folders, builders and mounts.
  Add a folder, builder, identity and tests before listing the app. Exercise
  the selector independently. Only [the catalogue](apps/home/home/catalogue.json)
  changes listing. Keep engines and runtime modules app-local.
- [Local commands](tools/suite.py) use [portable assembly](tools/suite_build.py).
  Run [mount checks](tools/check_mounts.py) after changing routes or preview.
  Test focused and full installs, nested paths, failure recovery and restart.
- [Package v1](docs/package-v1.md) defines static hosting and verification.
  Keep developer and release files separate. Use the whole suite revision
  for exact source links and preserve third-party terms.

Check root, branch, status, remotes, worktrees and diffs before editing. Preserve
unrelated work. Use a named task branch from the agreed local base. Keep main
and master protected. When hosted, fetch the verified origin first if authorized.
Keep operator data, credentials, experiments and output directories outside Git.

For a change spanning apps, check both and exercise navigation in both languages.
Review the full diff and commit identity. Report local and hosted checks separately.
Push only a task branch and open a PR when authorized. Only the owner merges.
Require a current base, all required checks on the latest revision and resolved
review threads. Never bypass review, force-update or delete a protected branch.
When asked to clean up, verify checks on the merged commit, fast-forward a clean
main and delete only merged task branches. Publication requires separate approval.
