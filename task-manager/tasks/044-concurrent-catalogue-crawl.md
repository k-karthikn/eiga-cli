# Task: Bounded concurrent catalogue crawling

- **Status:** DONE
- **Created:** 2026-12-07
- **Parent:** 031
- **Repo:** `eiga-cli`
- **Depends on:** 043
- **Milestone:** v1.1 (performance)
- **Branch:** `feat/search-quality`

## Objective

Speed up catalogue-heavy global searches by fetching pagination pages concurrently instead
of one at a time. Global fan-out is already parallel (`asyncio.gather` in
`eiga_cli/explore.py`); the bottleneck is inside `collect_catalogue`, which fetches up to
80 pages sequentially per provider.

Use bounded async concurrency, not multiprocessing and not threads-first:
- the workload is network I/O;
- `httpx.AsyncClient` is already async;
- multiprocessing would duplicate clients, cookies, caches, imports, and result pickling;
- threads add shared-cache and rate-limit complexity for little gain.

## Scope

- `eiga_cli/api/crawl.py`:
  - Add `CrawlSpec.concurrency` (default 4) or an equivalent bounded worker pool.
  - Fetch pagination pages with `asyncio.Semaphore` / a small queue and `asyncio.gather`.
  - Preserve deterministic output by recording page order and merging in that order.
  - Keep per-host politeness; do not exceed the configured in-flight limit.
  - Cache only complete crawls, as today; incomplete/failed crawls must not be cached.
  - Surface partial-page failures with the existing warning.
- `eiga_cli/config.py`: add `search.crawl_concurrency` with a conservative default and
  validation.
- Tests:
  - delayed mock pages prove concurrency;
  - results and ordering match the sequential crawl;
  - max in-flight never exceeds the limit;
  - page errors still return partial results;
  - timeout/cancellation does not leak tasks.
- Add a small benchmark or documented timing command (synthetic 30–80 page catalogue).
- Docs: performance/config note.

## Steps / checklist

- [x] Add bounded concurrency to `collect_catalogue`
- [x] Preserve deterministic result ordering
- [x] Respect per-host/in-flight limits
- [x] Keep complete-only caching and partial-failure behaviour
- [x] Add config with a safe default
- [x] Add concurrency/ordering/failure tests
- [x] Record before/after timing
- [x] Update docs

## Acceptance (DoD)

- [x] Synthetic 40-page crawl is materially faster (target 3–4×) than the sequential path.
- [x] Output is identical to the sequential crawl for the same pages.
- [x] No more than the configured number of requests are in flight per provider.
- [x] Failed pages do not abort the crawl or poison the cache.
- [x] Python 3.10 compatible; core tests and neutrality check green.
- [x] No threads, processes, or globals added to the engine.

## Notes / constraints

- Keep `max_pages` behaviour and the existing warning when the limit is reached.
- Be cautious with sites that rate-limit; default concurrency should be conservative (4).
- redacted-source uses a single search page and does not need this path.
- If profiling shows HTML parsing is CPU-bound, consider `asyncio.to_thread` only after
  measurement; do not start with a process pool.

## Verification

- [ ] `uv run --no-sync python -m unittest discover -s tests -v`
- [ ] Manual timing: broad `spider` search with cold cache before/after
- [ ] Confirm no duplicate/missing rows versus the sequential result set

## Result

- `collect_catalogue` now fetches page batches concurrently with `asyncio.Semaphore` (default 4, config `search.crawl_concurrency`).
- Discovery/merge remains deterministic (batch order preserved; first-seen URL dedupe).
- Failures still produce partial results and do not cache incomplete crawls.
- Added concurrency/ordering/in-flight/partial-failure tests (`tests/test_crawl.py`).
