# Task: Core metadata providers for explore v2

- **Status:** TODO
- **Created:** 2026-12-07
- **Parent:** 031
- **Repo:** `eiga-cli`
- **Depends on:** 032, 038
- **Milestone:** v2
- **Branch:** `feat/explore-v2`

## Objective

Add the optional metadata stage: resolve a free-text query to ranked title/year/type
candidates, keyless by default, degrading to v1 behavior on any failure.

## Scope

- `eiga_cli/metadata.py` (pure, no UI):
  - `MetadataCandidate(title, year, kind, source_id, provider, rank=None, poster=None)`.
  - Provider protocol + `async search_metadata(query, year=None, *, client) -> list[...]`.
  - **Default:** `ImdbSuggestionProvider` — `v2.sg.media-imdb.com/suggestion/<first-char>/<q>.json`;
    map `id/l/y/qid/rank`; handle leading-char path + encoding; filter non-title types.
  - **Fallback:** `CinemetaProvider` — `v3-cinemeta.strem.io/catalog/{type}/top/search=<q>.json`;
    map `imdb_id/name/type/releaseInfo`.
  - **Optional keyed:** `TmdbProvider`, `OmdbProvider` (only if configured).
- Config: `metadata.provider = auto|imdb|cinemeta|tmdb|omdb|off`, `metadata.tmdb_key`,
  `metadata.omdb_key`, `metadata.timeout`. `auto` = imdb → cinemeta → empty.
- Injected `httpx.AsyncClient` (no globals); polite UA; short-lived cache; strict timeout.
- Any failure → `[]` (caller falls back to raw query); never raise into the CLI.
- Tests via `httpx.MockTransport`: parsing for each provider, fallback order, timeout,
  malformed payload, keyless default, keyed provider disabled without a key.

## Steps / checklist

- [ ] `MetadataCandidate` + protocol + `search_metadata`
- [ ] IMDb suggestion provider (parse + leading-char URL + timeout)
- [ ] Cinemeta fallback provider
- [ ] TMDB/OMDb optional providers + config keys
- [ ] Config wiring + cache + UA + failure→empty
- [ ] Tests (mock transport) for all above
- [ ] No UI imports; core-neutral

## Acceptance (DoD)

- [ ] `search_metadata("spider")` returns a ranked candidate list keyless.
- [ ] IMDb failure cleanly falls back to Cinemeta, then `[]`.
- [ ] No key required for the default path; keyed providers inert without config.
- [ ] Tests green; core neutrality check green.

## Notes / constraints

- IMDb suggestion is undocumented and ToS-restricted; keep it swappable and documented.
- Do not add prompts here — wiring is 040.
- Never block the CLI on metadata: timeout + empty fallback.

## Verification

- [ ] `uv run --no-sync python -m unittest discover -s tests -v`
- [ ] Manual (skippable): live `search_metadata("spider")` returns candidates
