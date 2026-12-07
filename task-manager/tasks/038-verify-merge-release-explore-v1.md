# Task: Verify, merge, and release explore v1

- **Status:** DONE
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

- [x] Core tests + CI green (161 tests; PR #7 checks passed)
- [x] Manual verification matrix above (live `spider` fan-out: redacted-source 16, redacted-source 56, redacted-source 0; fixture timeout/error and zero-extension cases)
- [x] Core neutrality check green
- [x] PR review + merge to `main` (PR #7 squash-merged as `cc4994a`)
- [x] Run release workflow (minor bump) → `v0.9.0` (run 47864717038)
- [x] Verify published artifacts/checksums (`SHA256SUMS` OK for linux-x86_64)
- [x] Install released artifact and smoke-test global search (`extensions install --ref v0.2.0`, providers load, fan-out works)
- [x] Update task statuses (032–038 DONE; epic progress)

## Acceptance (DoD)

- [x] `main` contains v1 with green CI.
- [x] A published release installs and `eiga -s` works.
- [x] No regression in existing commands.

## Notes / constraints

- Extension tag `v0.2.0` (035) must be installable against the released core.
- If release workflow fails, follow `030` learnings; do not hand-edit artifacts.

## Verification

- [x] `eiga --version` shows the new minor (`eiga-cli 0.9.0`)
- [x] Fresh install + `eiga -s "spider"` works (released binary + tag install)
