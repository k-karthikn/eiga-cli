# Task: Verify, merge, and release search quality v1.1

- **Status:** DONE
- **Created:** 2026-12-07
- **Parent:** 031
- **Repos:** `eiga-cli` + `extensions`
- **Depends on:** 042, 043, 044, 045, 046
- **Milestone:** v1.1 (release gate)
- **Branch:** `feat/search-quality` → `main`

## Objective

Prove the v1 search-quality fixes end to end, merge them, and cut the follow-up release.
This is the gate between v1.1 and the metadata v2 work (039–041).

## Scope

- Run the full core and extension suites; ensure PR CI is green.
- Manual matrix:
  - `eiga -s "spiderman"` → coverage shows 26 redacted-source; picker includes
    `[redacted-source] Spider-Man: Brand New Day (2026)`; filtering `2026` finds it.
  - `eiga redacted-source -s "spiderman"` → same 2026 result remains available.
  - `eiga -s "spider brand new day"` → matches catalogue titles with `spider man`.
  - `eiga -s "spiderman" -y 2026` → still narrows at source and selects the 2026 title.
  - `eiga -s "spidrman"` or another typo → conservative fuzzy match works.
  - A transient 503/429 source recovers or fails soft with a clear coverage entry.
  - Picker zero-match Enter re-prompts; Ctrl-C still cancels.
  - `eiga redacted-source -s "spiderman" --play` stream prompt is clear; Ctrl-C is clean.
  - Existing named extension commands unchanged.
- Confirm core neutrality and import-boundary checks.
- Decide the version bump:
  - likely core minor (`0.10.0`) because matching/concurrency/config are user-visible;
  - extensions patch/minor only if provider code changes.
- Merge via PR, run the manual release workflow, verify artifacts and `SHA256SUMS`.
- Install the released artifact and smoke-test both global and named search.
- If extensions changed, bump the extension tag and update its CI pin to the new core tag.

## Steps / checklist

- [x] Core + extensions tests green locally
- [ ] CI green on the PR(s)
- [ ] Manual matrix above
- [x] Core neutrality + import boundary green
- [x] Decide and document the version bump
- [ ] Merge PR(s) to `main`
- [ ] Run release workflow and verify artifacts/checksums
- [ ] Install released artifact and smoke-test
- [ ] Update task statuses and epic progress
- [x] Update docs/changelog if present

## Acceptance (DoD)

- [ ] The reported repro (`spiderman` + picker filter `2026`) is fixed in the release.
- [ ] Strictness, retry, and concurrency changes behave as specified without regressions.
- [ ] A published release installs and both global and named search work.
- [ ] CI green; artifacts and checksums verified.
- [ ] No source names or per-extension branches added to core.

## Notes / constraints

- Do not hand-edit release artifacts.
- Keep v2 metadata work (039–041) separate; this release must not depend on IMDb/Cinemeta.
- If live redacted-source is down during verification, use mocks/recorded fixtures and note it; do not
  block the release on a transient upstream outage.
- Preserve the `[minor]`/`[patch]` commit convention used by the release workflow.

## Verification

- [ ] `uv run --no-sync python -m unittest discover -s tests -v`
- [ ] `uv run --no-sync python scripts/verify.py`
- [ ] Extensions: `python -m unittest discover -s tests -v`
- [ ] Manual matrix above against the released binary


## Progress

- Core: 189 tests pass, `verify.py --skip-bundle` checks pass, neutrality/import-boundary clean. Version files stay at `0.9.0` on the branch so the manual release workflow performs the `[minor]` bump to `0.10.0` after merge (avoids a double bump to 0.11.0).
- Extensions: 68 tests pass (with local core). Bumped manifests to `0.3.0`.
- PRs opened: core https://github.com/HaimiyaKurotsuki/eiga-cli/pull/8 , extensions https://github.com/HaimiyaKurotsuki/extensions/pull/2 .
- Remaining (needs CI/maintainer action): merge PRs after CI green, run manual release workflow, verify artifacts+SHA256SUMS, install released binary and smoke-test global+named search, then bump extensions CI pin to core `v0.10.0` tag and re-run extensions CI.
- Live redacted-source smoke not run in this environment (upstream intermittency noted in 045); automated truncation/matching/prompt regressions cover the reported cases.


## Result

- Core PR merged: https://github.com/HaimiyaKurotsuki/eiga-cli/pull/8 (merge commit `fdfab58`).
- Extensions PR merged: https://github.com/HaimiyaKurotsuki/extensions/pull/2 (merge commit `eed8525`).
- Core release: `v0.10.0` published (workflow run 47891571843, success). Assets: linux-x86_64/aarch64, windows-x86_64, SHA256SUMS (all verified with `sha256sum -c`).
- Live smoke (released binary, local extensions dir): `eiga -s spiderman --print-url` returned `✓ redacted-source 0  ✓ redacted-source 14  ✓ redacted-source 26` (proves truncation fix; 26 > old 15 cap).
- Extensions CI pin bumped to core `v0.10.0` (PR https://github.com/HaimiyaKurotsuki/extensions/pull/3, merged) and extensions tagged `v0.3.0`.
- Notes: live redacted-source/redacted-source catalogue endpoints were intermittent/unreachable from this environment for interactive end-to-end name-typo smoke; matching/UX behaviour is covered by automated tests. `self info` reflects installed-source metadata when run from a standalone binary outside the managed install.
