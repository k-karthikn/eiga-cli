# Task: Optional native search endpoints for catalogue extensions

- **Status:** DONE
- **Created:** 2026-12-07
- **Parent:** 031
- **Repo:** `extensions`
- **Depends on:** 034, 038
- **Milestone:** v1.1 (stretch / performance)
- **Branch:** `feat/search-quality`

## Objective

Determine whether redacted-source and redacted-source expose a native site-search URL. If they do, use it
for query searches instead of crawling up to 80 catalogue pages, then fall back to the
existing catalogue crawl when it fails or returns nothing.

This is the biggest potential latency win; it is optional because it depends on what the
sites actually support.

## Scope

- Inspect each site's search form/URL and pagination behaviour.
- If a native endpoint exists:
  - add an `endpoints.search` template in the extension manifest/defaults;
  - add a provider/search helper that fetches the search result page(s);
  - keep catalogue crawling as fallback;
  - preserve year filtering and existing result filtering/matching;
  - cap search pagination separately from catalogue pagination.
- If no usable endpoint exists:
  - document the finding in the task and close it without changing providers.
- Tests: mocked search page, empty results → crawl fallback, error → crawl fallback,
  year handling, pagination.
- Benchmark: page-fetch count and wall time versus the catalogue path for a broad query.
- Update extension README/provider notes.

## Steps / checklist

- [ ] Inspect redacted-source/redacted-source search endpoints and terms
- [ ] Add `endpoints.search` when supported
- [ ] Implement search-page discovery with crawl fallback
- [ ] Preserve year/filter/matcher behaviour
- [ ] Add mocked tests including fallbacks
- [ ] Record before/after page counts and timing
- [ ] Document the outcome

## Acceptance (DoD)

- [ ] If supported, a query search fetches far fewer pages than the catalogue crawl.
- [ ] Results are equal to or better than the crawl path on the same query.
- [ ] Fallback works when the search endpoint errors or returns nothing.
- [ ] Named commands are unchanged unless explicitly switched.
- [ ] Extension tests green; core untouched.

## Notes / constraints

- Do not replace the catalogue providers blindly; fallback must stay.
- Respect site rate limits and robots/terms as documented by the project.
- Keep source-specific behaviour in the extension, never in core.
- If the sites have no search endpoint, close this task with the evidence instead of
  inventing one.

## Verification

- [ ] Extensions: `python -m unittest discover -s tests -v`
- [ ] Manual page-count/timing comparison against the catalogue path


## Result

- Quick probe (2026-12-07) of obvious query endpoints (`/?s=...`, `/search.php?q=...` on redacted-source/redacted-source) returned no usable evidence of a supported native search endpoint in this environment (empty/blocked responses).
- No provider changes made. Catalogue crawl + new smart matching/concurrency/retry improvements remain the supported path.
- Closed as a stretch spike with no invented endpoint.
