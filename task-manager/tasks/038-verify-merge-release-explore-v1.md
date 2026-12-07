# Task: Verify, merge, and release explore v1

- **Status:** IN_PROGRESS
- **Created:** 2026-12-07
- **Parent:** 031
- **Repos:** `eiga-cli` + `extensions`
- **Depends on:** 033, 034, 035, 036, 037
- **Milestone:** v1 (release milestone)
- **Branch:** `feat/explore-v1` → `main`

## Objective

Prove v1 works end-to-end, merge it, and cut the first minor core release. This is the
gate between v1 and v2 work.

## Scope

- Run the full core test suite + new tests; ensure CI is green on the PR.
- Run `scripts/verify.py` (or the project's verification entry) if applicable.
- Manual live verification with real extensions installed:
  - `eiga -s "spider"` → merged flat `[source]` list + coverage summary
  - `eiga -s "spider" -y 2002` → year narrowing
  - one extension disabled/uninstalled → others still return
  - simulated timeout → partial results + `✗` summary
  - `eiga --no-extensions -s "spider"` → clear install hint
  - existing commands unchanged (`eiga redacted-source -s ...`)
- Confirm core neutrality check passes.
- Merge `feat/explore-v1` into `main` via PR.
- Trigger `release.yml` (`workflow_dispatch`) for a **minor** bump (e.g. `0.9.0`).
- Verify release artifacts + `SHA256SUMS`; install one artifact and smoke-test `eiga -s`.

## Steps / checklist

- [ ] Core tests + CI green
- [ ] Manual verification matrix above
- [ ] Core neutrality check green
- [ ] PR review + merge to `main`
- [ ] Run release workflow (minor bump)
- [ ] Verify published artifacts/checksums
- [ ] Install released artifact and smoke-test global search
- [ ] Update task statuses (032–038 DONE; epic progress)

## Acceptance (DoD)

- [ ] `main` contains v1 with green CI.
- [ ] A published release installs and `eiga -s` works.
- [ ] No regression in existing commands.

## Notes / constraints

- Extension tag `v0.2.0` (035) must be installable against the released core.
- If release workflow fails, follow `030` learnings; do not hand-edit artifacts.

## Verification

- [ ] `eiga --version` shows the new minor
- [ ] Fresh install + `eiga -s "spider"` works
