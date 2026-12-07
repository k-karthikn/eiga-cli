"""Pure fan-out and merge engine for global search.

This module deliberately has no UI, prompt, registry, or application imports:
callers build :class:`SearchTask` objects (bound to an extension context) and
render the returned outcomes themselves. Keep it that way so it stays unit
testable and import-safe.
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from typing import Awaitable, Callable, Sequence

from .api.types import SearchResult

DEFAULT_TIMEOUT = 20.0
DEFAULT_PER_SOURCE = 15
STATUS_OK = "ok"
STATUS_TIMEOUT = "timeout"
STATUS_ERROR = "error"


@dataclass(frozen=True)
class SearchTask:
    """A named async callable that returns search results for one source."""

    source: str
    run: Callable[[], Awaitable[Sequence[SearchResult]]]


@dataclass
class TaskOutcome:
    source: str
    results: list[SearchResult] = field(default_factory=list)
    error: str | None = None
    timed_out: bool = False

    @property
    def status(self) -> str:
        if self.timed_out:
            return STATUS_TIMEOUT
        if self.error:
            return STATUS_ERROR
        return STATUS_OK


async def fan_out(tasks: Sequence[SearchTask], *,
                  timeout: float = DEFAULT_TIMEOUT) -> list[TaskOutcome]:
    """Run every task concurrently with a per-task timeout.

    One failing or hanging source never blocks the others. Outcomes are
    returned in task order so merged results stay deterministic.
    """

    async def run_one(task: SearchTask) -> TaskOutcome:
        try:
            results = await asyncio.wait_for(task.run(), timeout=timeout)
        except asyncio.TimeoutError:
            return TaskOutcome(task.source, error="timed out", timed_out=True)
        except Exception as exc:  # noqa: BLE001 - one bad source must not escape
            return TaskOutcome(task.source, error=str(exc) or exc.__class__.__name__)
        return TaskOutcome(task.source, list(results or []))

    raw = await asyncio.gather(*(run_one(task) for task in tasks), return_exceptions=True)
    outcomes: list[TaskOutcome] = []
    for task, item in zip(tasks, raw):
        if isinstance(item, BaseException):
            outcomes.append(TaskOutcome(task.source, error=str(item) or item.__class__.__name__))
        else:
            outcomes.append(item)
    return outcomes


def coverage(outcomes: Sequence[TaskOutcome]) -> list[tuple[str, int, str]]:
    """Return ``(source, result_count, status)`` for the summary line."""

    return [(outcome.source, len(outcome.results), outcome.status) for outcome in outcomes]


def merge(outcomes: Sequence[TaskOutcome], *, per_source: int = DEFAULT_PER_SOURCE,
          query: str | None = None, year: str | None = None) -> list[SearchResult]:
    """Merge outcomes into one ranked, deduplicated list.

    Ranking is deterministic: normalized exact title, then title prefix, then
    requested-year match, then provider score, then source order, then the
    source's own result order. Failed and timed-out sources are dropped.
    """

    normalized_query = _normalize(query) if query else ""
    normalized_year = str(year).strip() if year else None
    cap = max(0, int(per_source))
    seen_urls: set[str] = set()
    candidates: list[tuple[int, int, SearchResult]] = []

    for source_index, outcome in enumerate(outcomes):
        if outcome.timed_out or outcome.error:
            continue
        ordered = sorted(
            enumerate(outcome.results),
            key=lambda pair: (-_score(pair[1]), pair[0]),
        )
        kept = 0
        for _, result in ordered:
            if kept >= cap:
                break
            url_key = _url_key(result.url)
            if not url_key or url_key in seen_urls:
                continue
            seen_urls.add(url_key)
            candidates.append((source_index, len(candidates), result))
            kept += 1

    candidates.sort(
        key=lambda item: _rank_key(item[2], normalized_query, normalized_year,
                                   item[0], item[1])
    )
    return [result for _, _, result in candidates]


def _score(result: SearchResult) -> float:
    value = result.score
    if isinstance(value, (int, float)):
        return float(value)
    return 0.0


def _normalize(value: str) -> str:
    return " ".join(str(value).casefold().split())


def _url_key(url: str) -> str:
    return str(url or "").strip().split("#", 1)[0]


def _rank_key(result: SearchResult, query: str, year: str | None,
              source_index: int, order: int) -> tuple:
    title = _normalize(result.title)
    if query and title == query:
        title_rank = 3
    elif query and title.startswith(query):
        title_rank = 2
    elif query and query in title:
        title_rank = 1
    else:
        title_rank = 0
    year_rank = 1 if year and str(result.year or "").strip() == year else 0
    return (-title_rank, -year_rank, -_score(result), source_index, order)


__all__ = [
    "DEFAULT_PER_SOURCE",
    "DEFAULT_TIMEOUT",
    "STATUS_ERROR",
    "STATUS_OK",
    "STATUS_TIMEOUT",
    "SearchTask",
    "TaskOutcome",
    "coverage",
    "fan_out",
    "merge",
]
