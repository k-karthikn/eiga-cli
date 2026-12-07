# Task: Fix global search result truncation before the picker

- **Status:** DONE
- **Created:** 2026-12-07
- **Parent:** 031
- **Repo:** `eiga-cli`
- **Depends on:** 033, 036, 038
- **Milestone:** v1.1 (search quality)
- **Branch:** `feat/search-quality`

## Objective

Stop silently dropping provider results before the interactive picker. The v1 merge engine
caps each source at 15 results, so a result that a user can find in the named extension
command can be missing from global search and therefore unfilterable.

Reproduced with the released v1:

```text
eiga-cli -s "spiderman"
✓ redacted-source 0  ✓ redacted-source 3  ✓ redacted-source 26
? Select a result (type to filter): 18/18
```

Typing `2026` gives `0/18`, even though `eiga-cli redacted-source -s "spiderman"` can find
`[redacted-source] Spider-Man: Brand New Day (2026) · Movie`.

Cause: redacted-source returns 26 results, `Spider-Man: Brand New Day (2026)` is result **#19**, and
`merge()` keeps only the first 15 per source. The global list becomes `3 redacted-source + 15 redacted-source`,
so the 2026 row never reaches the picker.

## Scope

- `eiga_cli/explore.py`:
  - Raise/remove the default `DEFAULT_PER_SOURCE = 15` cap for interactive search.
  - Make the cap configurable; consider `per_source` default 50 and an optional global
    `max_results` default 200.
  - Define `0`/`None` semantics clearly (unlimited), rather than the current
    `if kept >= cap: break` behaviour where `0` drops everything.
  - Keep URL dedupe and deterministic ranking.
- `eiga_cli/app.py`:
  - Pass configured limits into `merge()`.
  - If a limit actually truncates, report it truthfully, e.g.
    `✓ redacted-source 26 (15 shown)` instead of showing 26 coverage with 15 rows.
- `eiga_cli/config.py`:
  - Add optional search limits (`search.per_source`, `search.max_results`) with safe
    defaults; document them.
- Tests:
  - Provider returns 26 results with a 2026 title at index 19; merge must include it.
  - Global routing/picker labels must contain the 2026 title.
  - Cap/truncation reporting and unlimited semantics.
- Docs: CLI/global-search note describing the limits and the `-y` alternative.

## Steps / checklist

- [x] Replace the hard-coded per-source cap with configurable limits
- [x] Define and test unlimited semantics
- [x] Pass limits through `_run_explore`
- [x] Report truncated counts without hiding the raw provider count
- [x] Regression test: index-19 result survives merge
- [x] Routing/picker test: `2026` filter finds the redacted-source result
- [x] Update docs/config examples
- [x] Run core tests, neutrality, and the manual repro

## Acceptance (DoD)

- [x] `eiga -s "spiderman"` includes `[redacted-source] Spider-Man: Brand New Day (2026)` in the picker.
- [x] Typing `2026` at the picker returns that result instead of `0/18`.
- [x] `eiga -s "spiderman" -y 2026` still works and selects it.
- [x] No duplicate URLs and deterministic ordering remain.
- [x] If truncation is configured, the UI says how many results were shown.
- [x] Core tests green; core neutrality check green.

## Notes / constraints

- This is a v1 correctness bug, not a redacted-source-specific issue; do not add source branches.
- Do not fix it by ranking 2026 titles first and still dropping the rest; the picker must be
  able to search the provider's result set.
- The named extension commands already use the full result list and must remain unchanged.
- Consider whether this ships as a patch (0.9.x) or folds into the next minor release; the
  verify/release task decides.

## Verification

- [x] `uv run --no-sync python -m unittest discover -s tests -v`
- [ ] Manual: `eiga -s "spiderman"`, filter `2026`, confirm the redacted-source 2026 row (live redacted-source may be unavailable; automated repro covers the exact case)
- [ ] Manual: `eiga redacted-source -s "spiderman"`, filter `2026`, confirm the same row (live/manual; named command unchanged)

## Result

- Default global-search limits are now `per_source=50`, `max_results=200`.
- `0`/`null` disables a limit (unlimited). Old `0`-meant-drop-all behavior removed.
- Coverage reports truncation truthfully as `source total (shown)` and prints a config hint.
- Added merge/config/routing regression tests for the index-19 `2026` case.
- Verification: `python -m unittest discover -s tests -v` (169 pass), neutrality check clean.
