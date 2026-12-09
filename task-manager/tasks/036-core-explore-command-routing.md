# Task: Core explore command routing and picker

- **Status:** DONE
- **Created:** 2026-12-07
- **Parent:** 031
- **Repo:** `eiga-cli`
- **Depends on:** 032, 033, 034 (for live use)
- **Milestone:** v1
- **Branch:** `feat/explore-v1`

## Objective

Wire the v1 experience: when the user passes a search with **no command**
(`eiga -s "spider"`), build a task per registered provider, fan out, print a coverage
summary, show one flat `[source]` picker, and hand the chosen result to resolution.

## Scope

- Routing in `eiga_cli/app.py::main`: if `command is None` and a search query is present →
  run explore. Add `explore` to `RESERVED_COMMANDS` in `registry.py` and expose it as a
  built-in (like `extensions`/`self`).
- Build per-provider contexts by extracting the existing context construction from
  `_run_command` into a reusable helper (http client, scraper, cache, prompts, settings,
  `ctx.download`). Reuse, don't duplicate.
- Skip `aggregate=True` providers during global fan-out.
- Coverage summary before the picker (via `eiga_cli/ui.py::status` while running):
  `✓ source-y 8  ✓ source-a 5  ✗ source-b (timeout)`.
- Flat fuzzy picker: promote `choose_link`/add a `SearchResult` variant whose labels are
  `[source] title`, preserving fuzzy filtering.
- Resolution: if the provider has a `resolve` hook, call it; otherwise use
  `resolve_chain` with a default `ResolveSpec`. Then continue the existing media path
  (player/download) unchanged.
- Zero extensions → clear message + `eiga extensions install <name>` hint; return non-zero.
- Pass `-y/--year` through to providers that declare `year` support; surface per-source
  validation errors (e.g. year required) as notes, not fatal errors.

## Steps / checklist

- [x] Extract reusable context-building helper from `_run_command`
- [x] Route no-command + search → explore
- [x] Register reserved `explore` built-in command
- [x] Build tasks from `registry.search_providers` (skip aggregates)
- [x] Coverage summary + flat `[source]` picker
- [x] Resolve via provider hook or generic `resolve_chain`; hand off to media path
- [x] Zero-extension message and install hint
- [x] `-y` passthrough + per-source error notes
- [x] Tests: routing decision, aggregate exclusion, label formatting, zero-ext path,
      resolution hand-off (mocked)

## Acceptance (DoD)

- [x] `eiga -s "<q>"` with installed adapters works end-to-end.
- [x] A timeout/failure shows in the summary without aborting.
- [x] `eiga <existing-command> ...` behaves exactly as before.
- [x] No source names or per-extension branches in core.

## Notes / constraints

- Keep the UI in `app.py`/`ui.py`; the engine (033) stays pure.
- Do not fetch metadata (v2 in 039/040).
- Preserve `--print-url`/non-interactive behavior where possible; full v2 handling in 040.
- **Post-release follow-up:** the fuzzy picker cancels when Enter is pressed with a
  zero-match filter because InquirerPy returns `None`; 046 fixes re-prompting/cancellation
  messaging. The list itself may also be truncated by the merge cap; see 042.

## Verification

- [x] `uv run --no-sync python -m unittest discover -s tests -v`
- [x] Manual: `eiga -s "spider"`, `eiga -s "spider" -y 2002`, `eiga --no-extensions -s "x"`
