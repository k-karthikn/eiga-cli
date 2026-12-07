# Task: Core explore fan-out and merge engine

- **Status:** IN_PROGRESS
- **Created:** 2026-12-07
- **Parent:** 031
- **Repo:** `eiga-cli`
- **Depends on:** 032
- **Milestone:** v1
- **Branch:** `feat/explore-v1`

## Objective

Provide a **pure, UI-free** engine that runs provider search tasks in parallel with a
per-task timeout, then merges outcomes into one ranked, deduped list with a coverage
summary. No metadata, no prompts, no routing.

## Scope

- `eiga_cli/explore.py` (base; layer-2 wiring comes in 036):
  - `SearchTask(source, run)` — a named async callable returning `list[SearchResult]`.
  - `TaskOutcome(source, results, error=None, timed_out=False)`.
  - `async fan_out(tasks, *, timeout=20.0) -> list[TaskOutcome]` using
    `asyncio.gather(..., return_exceptions=True)` and `asyncio.wait_for`.
  - `merge(outcomes, *, per_source=15) -> list[SearchResult]`:
    dedupe by URL, rank (normalized exact title → prefix → year match → source order),
    cap per source, preserve year/kind when present, drop failures.
  - `coverage(outcomes) -> list[tuple[str, int, str]]` for the summary line
    (`ok` / `timeout` / `error`).
- No imports of `app`, `ui`, `rich`, `InquirerPy`, `argparse`, or the registry; the caller
  builds `SearchTask`s (avoids circular imports and keeps it unit-testable).
- Optional `__main__` debug entry (e.g. `python -m eiga_cli.explore "spider"`) is allowed
  but must be inert on import.

## Steps / checklist

- [ ] Add `SearchTask`, `TaskOutcome`, `fan_out`, `merge`, `coverage`
- [ ] Enforce per-task timeout and partial-result behavior
- [ ] Implement dedupe/rank/cap deterministically
- [ ] Tests with fake tasks: all-ok, partial error, timeout, empty, duplicate URLs,
      per-source cap, ranking order
- [ ] Confirm module import has no side effects

## Acceptance (DoD)

- [ ] A hanging task yields a `timed_out` outcome without delaying others beyond timeout.
- [ ] Merged output is stable/deterministic for the same inputs.
- [ ] No UI/core-module imports; unit tests green.

## Notes / constraints

- Totals must not drop a source entirely because one result fails.
- Keep `source` labels in the results so the picker can render `[source] title`.
- Do not synthesize metadata fields that the extension did not provide.

## Verification

- [ ] `uv run --no-sync python -m unittest discover -s tests -v`
