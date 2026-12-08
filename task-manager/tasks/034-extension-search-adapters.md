# Task: Extension search adapters for explore

- **Status:** DONE
- **Created:** 2026-12-07
- **Parent:** 031
- **Repo:** `extensions-repo`
- **Depends on:** 032 (contract)
- **Milestone:** v1

## Objective

Expose each built-in extension's **existing** search as a non-interactive provider so core
can fan out without invoking interactive handlers. No scraper rewrites.

## Scope

For each extension, register a provider alongside the existing command (keep the current
`run()` handlers untouched):

- **source-y** — provider wraps `find_titles` + `settings.search_url`.
  `supports=("query","year")`, `year_mode="text"` (year folded into the query string).
  Provide a `resolve` hook that reuses the existing release/stream flow.
- **source-a** — provider wraps `list_movies`.
  `supports=("query","year")`, `year_mode="catalogue"` (year selects the catalogue path).
  Numeric/Regional-first queries still require a year: return a clear per-source error/empty
  instead of raising out of the fan-out.
- **source-b** — provider wraps the **default localized** listing; `year_mode="catalogue"`
  (Alternate-language mode may use `"filter"`). `supports=("query","year")`. Use a `defaults` mode flag
  for localized/Alternate-language instead of branching in core.
- **localized** — `aggregate=True` so core skips it in global fan-out (it already aggregates
  source-a + source-b and would duplicate results); it remains usable as a standalone command.

All providers return `list[SearchResult]` with `source` set to the display name
(`"source-y"`, `"source-a"`, `"source-b"`) and `year`/`kind` when known. **No prompts, no
`MediaRequest`** from the search function.

Provider-only `resolve` (when supplied) may return `MediaRequest` and reuse existing code.

## Steps / checklist

- [x] Add `provider.py` (or equivalent) in each extension; register in `register()`
- [x] source-y: search + `resolve` hook (release/stream flow)
- [x] source-a: search; handle year-required validation gracefully
- [x] source-b: search (localized default; Alternate-language via `defaults`)
- [x] localized: register `aggregate=True`, no fan-out duplicate
- [x] Bump each `eiga-extension.json` `api` to `">=1.1,<2.0"` and `version` to `0.2.0`
- [x] Tests: each provider returns non-interactive results with mocked scraper/pages;
      localized is aggregate; no prompt code reached
- [x] Update extension README provider note

## Acceptance (DoD)

- [x] Every provider can be called headlessly and returns `SearchResult`s.
- [x] Existing commands still work unchanged.
- [x] `localized` is excluded from global fan-out.
- [x] Tests green against the 1.1 API.

## Notes / constraints

- Do not move selectors/rules into core.
- Display names belong to the extension (`SearchResult.source`), never to core.
- Depends on the 1.1 contract being importable; coordinate with 032 landing.

## Verification

- [x] `python -m unittest discover -s tests -v` in `extensions-repo`
- [x] Install locally (`eiga-cli extensions install ...`) and confirm providers load
