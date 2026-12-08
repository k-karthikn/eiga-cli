# Task: Docs for explore v1 and provider API

- **Status:** DONE
- **Created:** 2026-12-07
- **Parent:** 031
- **Repos:** `eiga-cli` + `extensions-repo`
- **Depends on:** 032, 034, 036
- **Milestone:** v1

## Objective

Document the new public contract and the v1 user-facing behavior so extension authors and
users can adopt it without reading core code.

## Scope

- `docs/extension-api.md`: search-provider contract (`SearchResult`, `add_search_provider`,
  `supports`, `year_mode`, `aggregate`, optional `resolve`), API 1.1 compatibility rules,
  and the "optional, additive" guarantee.
- `docs/extensions.md` + `docs/extension-starter.md`: a minimal provider example, including
  "do not prompt in the search function" and "declare capabilities".
- `docs/extension-manifest.md`: note the api range bump (`>=1.1,<2.0`) for providers.
- `docs/cli.md` + `README.md`: global search (`eiga -s` with no command), coverage summary,
  `-y`, zero-extension behavior, and what v2 will add.
- `extensions-repo/README.md`: pinned install (`--ref v0.2.0`) + provider mention.
- Update epic 031 progress/status as milestones land.

## Steps / checklist

- [x] Provider API reference with copy-paste example
- [x] Capability flags + compatibility section
- [x] CLI/README global-search section
- [x] Extensions README install/pin update
- [x] Cross-link docs so v1 vs v2 is explicit

## Acceptance (DoD)

- [x] A reader can add a provider from the starter doc alone.
- [x] Docs match the shipped behavior and API version.
- [x] Examples are valid against the implementation.

## Notes / constraints

- Keep the v2 metadata section stubbed/marked "planned" here; complete it in 041.
- Do not document behavior that is not implemented.
