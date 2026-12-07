# Task: Verify, merge, and release search quality v1.1

- **Status:** TODO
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

- [ ] Core + extensions tests green locally
- [ ] CI green on the PR(s)
- [ ] Manual matrix above
- [ ] Core neutrality + import boundary green
- [ ] Decide and document the version bump
- [ ] Merge PR(s) to `main`
- [ ] Run release workflow and verify artifacts/checksums
- [ ] Install released artifact and smoke-test
- [ ] Update task statuses and epic progress
- [ ] Update docs/changelog if present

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
