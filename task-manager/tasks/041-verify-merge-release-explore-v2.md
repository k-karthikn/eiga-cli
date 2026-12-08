# Task: Verify, merge, and release explore v2

- **Status:** TODO
- **Created:** 2026-12-07
- **Parent:** 031
- **Repos:** `eiga-cli` + `extensions-repo`
- **Depends on:** 039, 040 (docs from 037)
- **Milestone:** v2 (release milestone)
- **Branch:** `feat/explore-v2` → `main`

## Objective

Finish and ship the metadata milestone: document it, verify it end-to-end, merge, and cut
the second minor release.

## Scope

- Docs: `metadata.*` config, disambiguation behavior, non-interactive/`-y` semantics,
  zero-extension metadata-only mode, and caveats (IMDb suggestion undocumented/ToS, no SLA,
  TMDB key + attribution, rate limiting). Update README/CLI/ext-API as needed.
- Full tests + CI green.
- Manual verification:
  - `eiga -s "spider"` → metadata picker → fan-out → `[source]` list
  - `eiga -s "spider" -y 2002` → skips/narrows the picker
  - `eiga --print-url -s "spider"` → top candidate, no prompt
  - `metadata.provider=off` → identical to v1
  - metadata endpoint failure (simulate) → raw-query fan-out
  - zero extensions → metadata-only + install hint
- Merge `feat/explore-v2` into `main` via PR.
- Trigger `release.yml` for a **minor** bump (e.g. `0.10.0`); verify artifacts/checksums;
  install and smoke-test.

## Steps / checklist

- [ ] Metadata docs (config, behavior, caveats)
- [ ] Full tests + CI green
- [ ] Manual verification matrix
- [ ] PR review + merge to `main`
- [ ] Run release workflow (minor bump)
- [ ] Verify artifacts/checksums; install + smoke-test
- [ ] Mark 039–041 DONE and close epic 031

## Acceptance (DoD)

- [ ] Released v2 works against installed extensions.
- [ ] v1 fallback is intact when metadata is off/failing.
- [ ] Docs cover config, behavior, and caveats.
- [ ] Epic 031 complete (all subtasks DONE).

## Notes / constraints

- Do not bundle any API key; keyed providers are user-configured only.
- Keep the metadata stage strictly optional — v1 behavior must remain the floor.

## Verification

- [ ] `eiga --version` shows the new minor
- [ ] Fresh install + ambiguous query + `-y` + non-interactive all behave as specified
