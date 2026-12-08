from __future__ import annotations

import asyncio
import re
from collections import deque
from dataclasses import dataclass, field
from typing import Sequence
from urllib.parse import parse_qs, urlsplit

import httpx
from ..ui import status, warn, console
from .errors import ScrapeError
from .fetch import Scraper
from .matching import matches
from .source import ChoiceSelectors
from .types import Link, Page


@dataclass(frozen=True)
class CrawlSpec:
    """Generic catalogue crawl settings.

    ``entry_selector`` and ``pagination_selector`` default to empty so core does
    not assume a specific site structure. Extensions should provide selectors.
    """

    entry_selector: str = ""
    pagination_selector: str = "a[rel=next]"
    junk_titles: Sequence[str] = ()
    max_pages: int = 80
    same_host: bool = True
    cache_key: str | None = None
    match_mode: str = "smart"
    concurrency: int = 4


@dataclass(frozen=True)
class ChoiceWalkSpec:
    choice_selectors: ChoiceSelectors = field(default_factory=ChoiceSelectors)
    pagination_selector: str = "a[rel=next]"
    max_pages: int = 50
    same_listing: bool = True
    unavailable_label: str = "Open episode page {page}"


def _same_listing(url: str, first_url: str) -> bool:
    first = urlsplit(first_url)
    candidate = urlsplit(url)
    if candidate.hostname != first.hostname:
        return False
    if candidate.path == first.path:
        return True
    prefix = first.path.rstrip("/") + "/"
    if not candidate.path.startswith(prefix):
        return False
    suffix = candidate.path[len(prefix):].rstrip("/")
    return bool(re.fullmatch(r"(?:page/)?\d+", suffix))


def _page_label(url: str) -> str:
    parts = urlsplit(url)
    number = parse_qs(parts.query).get("page", [None])[0]
    if not number:
        number = next((segment for segment in reversed(parts.path.split("/")) if segment), "?")
    return number or "?"


async def collect_catalogue(client: httpx.AsyncClient, scraper: Scraper, cache, start: str,
                            query: str | None = None, spec: CrawlSpec | None = None,
                            referer: str = "") -> list[Link]:
    spec = spec or CrawlSpec()
    pending = deque([start])
    visited: set[str] = set()
    cache_key = spec.cache_key or start
    cached = cache.load(cache_key) if cache is not None else None
    if cached is not None:
        return [link for link in cached if matches(link.title, query, mode=spec.match_mode)]

    concurrency = max(1, int(spec.concurrency or 1))
    semaphore = asyncio.Semaphore(concurrency)
    movies: dict[str, Link] = {}
    failures = 0

    async def fetch_one(index: int, total: int, url: str):
        async with semaphore:
            with status(f"Loading catalogue page {index}/{total}..."):
                return await scraper.fetch_page(client, url, referer)

    while pending and len(visited) < spec.max_pages:
        batch: list[str] = []
        while pending and len(visited) + len(batch) < spec.max_pages:
            url = pending.popleft()
            if url in visited or url in batch:
                continue
            batch.append(url)
        if not batch:
            break
        for url in batch:
            visited.add(url)

        total = min(spec.max_pages, max(len(visited), 1))
        tasks = [asyncio.create_task(fetch_one(len(visited) - len(batch) + i + 1, spec.max_pages, url))
                 for i, url in enumerate(batch)]
        results = await asyncio.gather(*tasks, return_exceptions=True)

        for url, item in zip(batch, results):
            if isinstance(item, Exception):
                if len(visited) == 1 and url == start:
                    if isinstance(item, ScrapeError):
                        raise item
                    raise ScrapeError(url, str(item) or item.__class__.__name__) from item
                failures += 1
                continue
            page = item
            for link in scraper.entries(page, spec.entry_selector, spec.junk_titles):
                movies.setdefault(link.url, link)
            for page_url in scraper.pages(page, spec.pagination_selector, same_host=spec.same_host):
                if page_url not in visited and page_url not in pending:
                    pending.append(page_url)

    if pending:
        warn(f"Search reached {spec.max_pages} pages. Add a year to narrow it.")
    if failures:
        warn(f"{failures} catalogue pages could not be loaded; results may be incomplete.")
    result = list(movies.values())
    if cache is not None and not failures and not pending:
        cache.save(cache_key, result)
    return [link for link in result if matches(link.title, query, mode=spec.match_mode)]


async def walk_choices(client: httpx.AsyncClient, scraper: Scraper, cache, first_page: Page,
                       first_choices: list[Link], spec: ChoiceWalkSpec | None = None) -> list[Link]:
    spec = spec or ChoiceWalkSpec()
    cache_key = first_page.url + "#release-choices"
    cached = cache.load(cache_key) if cache is not None else None
    if cached is not None:
        return cached
    found = {link.url: link for link in first_choices}
    pending = deque(scraper.pages(first_page, spec.pagination_selector))
    visited = {first_page.url}
    unavailable = []
    while pending and len(visited) < spec.max_pages:
        url = pending.popleft()
        if url in visited or (spec.same_listing and not _same_listing(url, first_page.url)):
            continue
        visited.add(url)
        try:
            page = await scraper.fetch_page(client, url, first_page.url)
        except ScrapeError:
            unavailable.append(url)
            continue
        if page.is_media:
            continue
        for link in scraper.choices(page, spec.choice_selectors, spec.choice_selectors.junk_titles):
            found.setdefault(link.url, link)
        for next_url in scraper.pages(page, spec.pagination_selector):
            if next_url not in visited and next_url not in pending:
                pending.append(next_url)
    if unavailable or pending:
        warn("Some episode pages could not be loaded. You can open them from the list.")
        for url in dict.fromkeys(unavailable + list(pending)):
            found.setdefault(url, Link(spec.unavailable_label.format(page=_page_label(url)),
                                       url, first_page.url))
    result = list(found.values())
    if cache is not None and not unavailable and not pending:
        cache.save(cache_key, result)
    return result
