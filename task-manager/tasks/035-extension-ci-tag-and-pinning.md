# Task: Extension repo CI, tag, and pinning

- **Status:** DONE
- **Created:** 2026-12-07
- **Parent:** 031
- **Repo:** `extensions-repo`
- **Depends on:** 034
- **Milestone:** v1

## Objective

Give `extensions-repo` repeatable checks and a pinned ref, so installs are reproducible and
the provider adapters are verified in CI. The repo currently has no CI, tags, or packaging.

## Scope

- Add `.github/workflows/ci.yml`:
  - matrix (e.g. Python 3.10 + 3.13), install `eiga-cli` (see note), run
    `python -m unittest discover -s tests -v`.
  - `paths-ignore` for docs; `workflow_dispatch` enabled.
- Ensure tests can import `eiga_cli.api` with the 1.1 contract:
  - Preferred: install from the released core once 038 ships; until then pin to the
    `feat/explore-v1` ref (or a commit SHA) so CI is not deadlocked.
- Tag a ref for pinning: create `v0.2.0` after adapters merge (all manifests already
  bumped to `0.2.0` in 034). Push the tag.
- README: document install with `--ref v0.2.0`, and the new provider capability.

## Steps / checklist

- [x] Add CI workflow (test both Pythons; install core dependency)
- [x] Confirm CI green on `main`
- [x] Tag `v0.2.0` and push
- [x] Update README install/pinning + provider notes
- [x] Verify `eiga-cli extensions install <git-url> --ref v0.2.0`

## Acceptance (DoD)

- [x] CI runs the extension tests on push/PR.
- [x] `v0.2.0` tag exists and installs cleanly.
- [x] README shows a working pinned install command.

## Notes / constraints

- Until core 1.1 is released, CI may need a pinned core ref; never leave CI red by design.
- Keep the workflow minimal; no packaging/publishing pipeline needed yet.

## Verification

- [x] CI log green
- [x] `eiga-cli extensions list` shows the pinned version after install
