"""Pure fan-out and merge engine for global search.

This module deliberately has no UI, prompt, registry, or application imports:
callers build :class:`SearchTask` objects (bound to an extension context) and
render the returned outcomes themselves. Keep it that way so it stays unit
testable and import-safe.
"""

from __future__ import annotations

import asyncio
from collections import Counter
from dataclasses import dataclass, field
from typing import Awaitable, Callable, Sequence

from .api.matching import match_score
from .api.types import SearchResult

DEFAULT_TIMEOUT = 20.0
# High enough that a provider's normal result set reaches the picker. These are
# safety valves, not ranking decisions: a user must be able to filter the same
# rows the named extension command can reach. ``0``/``None`` means unlimited.
DEFAULT_PER_SOURCE = 50
DEFAULT_MAX_RESULTS = 200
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


@dataclass(frozen=True)
class MergeStats:
    """Truthful accounting of what reached the picker.

    ``provider`` is the raw count per source, ``shown`` the number of merged
    rows, and ``dropped`` the rows removed by a configured limit (per-source or
    total). URL deduplication across sources is not counted as truncation.
    """

    provider: dict[str, int] = field(default_factory=dict)
    shown: dict[str, int] = field(default_factory=dict)
    dropped: dict[str, int] = field(default_factory=dict)

    def truncated(self, source: str) -> bool:
        return self.dropped.get(source, 0) > 0

    def shown_label(self, source: str, raw_count: int) -> str:
        """Return ``"26 (15 shown)"`` only when a limit actually hid rows."""

        if not self.truncated(source):
            return str(raw_count)
        return f"{raw_count} ({self.shown.get(source, 0)} shown)"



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


def merge(outcomes: Sequence[TaskOutcome], *, per_source: int | None = DEFAULT_PER_SOURCE,
          max_results: int | None = DEFAULT_MAX_RESULTS, query: str | None = None,
          year: str | None = None) -> list[SearchResult]:
    """Merge outcomes into one ranked, deduplicated list.

    Ranking is deterministic: normalized exact title, then title prefix, then
    requested-year match, then provider score, then source order, then the
    source's own result order. Failed and timed-out sources are dropped.
    ``per_source``/``max_results`` of ``0`` or ``None`` mean unlimited.
    """

    results, _ = merge_with_stats(outcomes, per_source=per_source,
                                  max_results=max_results, query=query, year=year)
    return results


def merge_with_stats(outcomes: Sequence[TaskOutcome], *,
                     per_source: int | None = DEFAULT_PER_SOURCE,
                     max_results: int | None = DEFAULT_MAX_RESULTS,
                     query: str | None = None,
                     year: str | None = None
                     ) -> tuple[list[SearchResult], MergeStats]:
    """Like :func:`merge`, but also reports what a configured limit hid."""

    normalized_query = _normalize(query) if query else ""
    normalized_year = str(year).strip() if year else None
    per_source_cap = _limit(per_source)
    total_cap = _limit(max_results)
    seen_urls: set[str] = set()
    candidates: list[tuple[int, int, SearchResult]] = []
    provider_counts: Counter[str] = Counter()
    dropped: Counter[str] = Counter()
    limited_by_total: Counter[str] = Counter()

    for source_index, outcome in enumerate(outcomes):
        if outcome.timed_out or outcome.error:
            continue
        provider_counts[outcome.source] += len(outcome.results)
        ordered = sorted(
            enumerate(outcome.results),
            key=lambda pair: (-_score(pair[1]), pair[0]),
        )
        kept = 0
        for position, (_, result) in enumerate(ordered):
            if per_source_cap is not None and kept >= per_source_cap:
                dropped[outcome.source] += _count_fresh(ordered[position:], seen_urls)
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
    if total_cap is not None and len(candidates) > total_cap:
        for source_index, _, _ in candidates[total_cap:]:
            limited_by_total[outcomes[source_index].source] += 1
        candidates = candidates[:total_cap]

    results = [result for _, _, result in candidates]
    shown: Counter[str] = Counter(
        outcomes[source_index].source for source_index, _, _ in candidates
    )
    stats = MergeStats(
        provider=dict(provider_counts),
        shown={source: shown.get(source, 0) for source in provider_counts},
        dropped={source: dropped.get(source, 0) + limited_by_total.get(source, 0)
                 for source in provider_counts},
    )
    return results, stats


def _limit(value: int | None) -> int | None:
    """Normalize a limit: ``None``/``0``/negative mean unlimited."""

    if value is None:
        return None
    try:
        number = int(value)
    except (TypeError, ValueError):
        return None
    return number if number > 0 else None


def _count_fresh(remaining: Sequence[tuple[int, SearchResult]],
                 seen_urls: set[str]) -> int:
    """Count rows a per-source cap would have hidden (ignoring duplicates)."""

    total = 0
    for _, result in remaining:
        url_key = _url_key(result.url)
        if url_key and url_key not in seen_urls:
            total += 1
    return total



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
    if query:
        match = match_score(result.title, query)
        if match is None:
            title_rank = 0
            match_strength = 0.0
        else:
            tier, strength = match
            # Keep exact/prefix semantics strong, but let smart matches rank above
            # unrelated rows without filtering anything out.
            if title == query:
                title_rank = 6
            elif title.startswith(query):
                title_rank = 5
            elif query in title:
                title_rank = 4
            else:
                title_rank = tier
            match_strength = strength
    else:
        title_rank = 0
        match_strength = 0.0
    year_rank = 1 if year and str(result.year or "").strip() == year else 0
    return (-title_rank, -year_rank, -match_strength, -_score(result), source_index, order)


__all__ = [
    "DEFAULT_MAX_RESULTS",
    "DEFAULT_PER_SOURCE",
    "DEFAULT_TIMEOUT",
    "STATUS_ERROR",
    "STATUS_OK",
    "STATUS_TIMEOUT",
    "MergeStats",
    "SearchTask",
    "TaskOutcome",
    "coverage",
    "fan_out",
    "merge",
    "merge_with_stats",
]
