# Task: Core search-provider contract and result types

- **Status:** DONE
- **Created:** 2026-12-07
- **Parent:** 031
- **Repo:** `eiga-cli`
- **Depends on:** —
- **Milestone:** v1
- **Branch:** `feat/explore-v1`

## Objective

Add an **optional, additive** search-provider capability to the extension API so
extensions can expose their existing search as a non-interactive call returning structured
results. This is the seam the explore engine uses; it changes no existing behavior.

## Scope

- Add `SearchResult` dataclass (separate from `Link`, do not modify `Link`):
  `title, url, source, referer="", year=None, kind=None, score=0.0`.
- Add a provider spec and `ExtensionRegistry.add_search_provider(...)` with:
  - `id` (extension id), `search` (async `fn(ctx, query, year) -> list[SearchResult]`),
  - `supports: tuple[str, ...] = ("query",)` — subset of `{"query","year"}`,
  - `year_mode: str = "none"` — one of `{"none","text","catalogue","filter"}`,
  - `aggregate: bool = False` — True means "skip during global fan-out" (e.g. a multi-source
    aggregator extension); still usable standalone,
  - optional `resolve: fn(ctx, result) -> MediaRequest | None` for sources with a custom
    link/release flow; when absent, core uses the generic `resolve_chain`,
  - optional `defaults: dict` (e.g. a mode flag) — never source-specific logic in core.
- Duplicate/conflict rules mirror `add_command`; store providers in
  `registry.search_providers` (id-keyed).
- Bump `API_VERSION` `1.0 → 1.1` in `eiga_cli/version.py`; confirm `api_compatible`
  semantics (old `>=1.0,<2.0` extensions still load; providers need `>=1.1`).
- Export `SearchResult` (and provider-facing types) from `eiga_cli/api/__init__.py`.
- Unit tests: registration, duplicate id rejection, capability defaults, API range checks.

## Steps / checklist

- [ ] Define `SearchResult` + provider spec (dataclasses) in `eiga_cli/api/`
- [ ] Implement `registry.add_search_provider(...)` + provider store
- [ ] Add optional `resolve` hook contract (core provides generic fallback in 036)
- [ ] Bump `API_VERSION` to `1.1`; keep ranges compatible
- [ ] Export public names from `eiga_cli/api/__init__.py`
- [ ] Tests for registration/conflicts/defaults/version compatibility
- [ ] Confirm core neutrality check still passes (no source names)

## Acceptance (DoD)

- [ ] Contract importable from `eiga_cli.api`; no existing extension breaks.
- [ ] No behavior change when no provider is registered.
- [ ] `python -m unittest` green; core neutrality check green.

## Notes / constraints

- Do **not** add UI, metadata, or fan-out here — contract only.
- Keep capability flags source-neutral; "aggregate" is generic, not "localized-specific".
- Landing this inert contract on `main` early is acceptable and unblocks extensions CI;
  otherwise pin extensions CI to the feature branch (see 035).
- Document the contract in 037 (docs), not here.

## Verification

- [ ] `uv run --no-sync python -m unittest discover -s tests -v`
- [ ] `rg -n -i "redacted-source|redacted-source|redacted-source|localized|localized|english" eiga_cli config/config.json` → no matches
