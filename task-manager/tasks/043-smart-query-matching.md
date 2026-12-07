# Task: Smart query matching for catalogue search

- **Status:** DONE
- **Created:** 2026-12-07
- **Parent:** 031
- **Repo:** `eiga-cli`
- **Depends on:** 032, 038, 042
- **Milestone:** v1.1 (search quality)
- **Branch:** `feat/search-quality`

## Objective

Make catalogue search tolerant of normal title variations without turning every query into
a loose match. Current filtering is an exact contiguous substring check on normalized text:

```python
needle in normalized(link.title)
```

This produces confusing misses:

| Query | Title | Current |
| :--- | :--- | :--- |
| `spider` | `Spider Man Brand New Day` | match |
| `spiderman` | `Spider-Man` (`spider man`) | **miss** |
| `spider brand new day` | `Spider Man Brand New Day` | **miss** |
| `spidrman` | `Spider-Man` | **miss** |

redacted-source uses the site's own search and is not affected; redacted-source and redacted-source catalogue
providers are.

## Scope

- Add a shared, source-neutral matcher in core:
  - `eiga_cli/api/matching.py` (preferred) or extend `eiga_cli/utils.py`.
  - `match_score(title, query) -> (tier, score) | None`.
  - Tiers, best first:
    1. exact normalized title match;
    2. compact match with spaces/punctuation removed (`spiderman` ↔ `spider man`);
    3. order-independent all-token match (`spider brand new day` matches
       `Spider Man Brand New Day`);
    4. conservative fuzzy match for typos (e.g. `difflib.SequenceMatcher`, high threshold);
    5. existing substring fallback.
  - Guards: meaningful anchor token, stopword handling (`the`, `a`, `of`), minimum token
    length for fuzzy, and a score/cap to avoid broad false positives.
- Use the matcher in `eiga_cli/api/crawl.py::collect_catalogue` for both live and cached
  result filtering so cache hits behave consistently.
- Use the same scoring in `eiga_cli/explore.py::merge`/ranking where appropriate; do not
  remove results just because of score.
- Export the helper from `eiga_cli/api/__init__.py` for extensions that do their own
  filtering.
- Config: `search.matching = "smart"` (default) / `"strict"` (old behaviour) for escape and
  debugging.
- Docs: extension API note and CLI search behaviour.
- Tests: exact/compact/token/fuzzy cases, negative cases, year tokens, Unicode/localized,
  cache-path filtering, strict mode, and no source names in core.

## Steps / checklist

- [x] Implement `match_score` with tiers and guardrails
- [x] Wire into `collect_catalogue` (live + cached paths)
- [x] Use consistent scoring in explore ranking
- [x] Export from `eiga_cli.api`
- [x] Add `search.matching` config with `smart` default and `strict` fallback
- [x] Add positive/negative matcher tests
- [x] Update docs and extension API reference
- [x] Run core tests and neutrality check

## Acceptance (DoD)

- [x] `spiderman` matches `Spider-Man`, `Spider Man`, and `Spiderman`.
- [x] `spider brand new day` matches `Spider Man Brand New Day`.
- [x] A typo such as `spidrman` matches `Spider-Man` within the chosen threshold.
- [x] `search.matching = "strict"` restores the v1 substring behaviour.
- [x] Unrelated titles are not returned just because a stopword matches.
- [x] Cache hits filter with the same matcher as fresh crawls.
- [x] Core tests green; neutrality check green.

## Notes / constraints

- Keep the matcher generic; no source names, provider IDs, or language-specific branches.
- Fuzzy matching is a last resort; prefer compact and all-token matching for predictable
  results.
- Keep results deterministic and stable across cache/no-cache runs.
- Do not change redacted-source's site-search path; only adapters that filter catalogue titles benefit.
- Ensure Python 3.10 compatibility.

## Verification

- [ ] `uv run --no-sync python -m unittest discover -s tests -v`
- [ ] Manual: `eiga -s "spiderman"`, `eiga -s "spider brand new day"`, then repeat after a
      warm cache

## Result

- Added `eiga_cli/api/matching.py` (`normalize_text`, `compact_text`, `match_score`, `matches`) with smart/strict modes.
- `collect_catalogue` now filters live and cached rows with the same matcher (`CrawlSpec.match_mode`, default smart).
- Explore ranking uses `match_score` for smarter title ordering without dropping results.
- Exported matching helpers from `eiga_cli.api`; added `search.matching` config (default `smart`).
- Updated redacted-source/redacted-source to pass configured match mode.
- Tests: `tests/test_matching.py` + full core suite and extension suite pass; neutrality clean.
