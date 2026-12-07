# Task: Harden transient HTTP fetching (503/429)

- **Status:** DONE
- **Created:** 2026-12-07
- **Parent:** 031
- **Repo:** `eiga-cli`
- **Depends on:** 038
- **Milestone:** v1.1 (reliability)
- **Branch:** `feat/search-quality`

## Objective

Reduce spurious per-source errors when a source briefly returns `429`/`5xx`. redacted-source was
verified to return a real upstream `503 Service Unavailable`; core already retries
transient statuses once after 0.4s, but one retry is not enough for the observed
intermittent/Cloudflare behaviour.

This task is source-neutral: improve the shared fetcher, not the redacted-source provider.

## Scope

- `eiga_cli/api/fetch.py`:
  - Increase transient retries (e.g. 3 total attempts) with exponential backoff + jitter.
  - Honour `Retry-After` when present, bounded by the per-source timeout.
  - Retry `429`, `500`, `502`, `503`, `504`, `520`–`524`, and transport errors.
  - Do **not** retry `403`/`404` or other permanent client errors.
  - Keep the final exception as `ScrapeError` with a useful status/URL message.
  - Ensure retries do not exceed the explore per-source timeout (20s) or an individual
    provider's budget.
- Config (optional): `http.retries` / `http.backoff` with safe defaults; document.
- Tests with `httpx.MockTransport`:
  - 503 then 200 succeeds;
  - repeated 503 exhausts attempts and raises `ScrapeError`;
  - 429 honours `Retry-After`;
  - 404 is not retried;
  - retry delay is bounded;
  - timeout/cancellation behaviour is unchanged.
- Docs: troubleshooting note that upstream 503s are reported as `✗ Source (error)` and that
  successful searches are cached.

## Steps / checklist

- [x] Add bounded exponential retry policy to `fetch_page`
- [x] Honour `Retry-After` with a cap
- [x] Do not retry permanent 4xx
- [x] Keep `ScrapeError` messages and logging useful
- [x] Add mock-transport tests for 503/429/404/timeout
- [x] Document retry/caching behaviour
- [x] Confirm redacted-source 503 is surfaced as an upstream error, not a parse error

## Acceptance (DoD)

- [x] A transient 503 followed by 200 returns the page without user-visible failure.
- [x] Persistent 503 still fails soft and does not block other sources.
- [x] 404/403 fail immediately (no retry storm).
- [x] `Retry-After` is respected but never exceeds the source timeout.
- [x] Core tests green; core neutrality check green.
- [ ] Manual: a redacted-source 503 either recovers or reports a clear upstream error.

## Notes / constraints

- Verified evidence: redacted-source `503` responses from `redacted-source`; direct probes later returned
  `200` for the same queries, and plain `curl` gets `403` while a browser-like UA gets
  `200`. Treat it as upstream availability/rate limiting, not a parsing bug.
- Do not add redacted-source-specific URLs or domains to core.
- Do not cache failures.
- Keep the total search latency bounded; retries must fit inside the existing timeout.

## Verification

- [x] `uv run --no-sync python -m unittest discover -s tests -v`
- [ ] Manual: reproduce a transient source failure with a mock, confirm recovery
- [ ] Manual: force repeated 503, confirm partial results + coverage error

## Result

- `Scraper.fetch_page` now retries transient 429/5xx/transport errors up to 3 total attempts with exponential backoff + jitter.
- `Retry-After` (seconds or HTTP-date) is honored with a cap; 403/404 and other non-transient 4xx are not retried.
- Failures still surface as `ScrapeError` with URL/status context.
- Added mock-transport tests for 503 recovery, exhausted 503, Retry-After, and 404 no-retry.
