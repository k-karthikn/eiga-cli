from __future__ import annotations

import re
from dataclasses import dataclass, field

import httpx

from ..ui import status
from ..utils import canonical_url
from .crawl import ChoiceWalkSpec, walk_choices
from .errors import ScrapeError
from .fetch import Scraper
from .prompts import choose_link
from .source import ChoiceSelectors
from .types import Link


@dataclass(frozen=True)
class ResolveSpec:
    choice_selectors: ChoiceSelectors = field(default_factory=ChoiceSelectors)
    pagination_selector: str = ".pagination a[href], .pagecontent a[href], a[rel=next]"
    server_label_pattern: str = r"\b(?:server|mirror)\b"
    max_hops: int = 25
    hls_policy: str = "error"


@dataclass(frozen=True)
class _ChoiceState:
    current: Link
    choices: list[Link]
    visited: set[str]
    server_backups: list[Link]


async def resolve_chain(client: httpx.AsyncClient, scraper: Scraper, cache, initial: Link,
                        spec: ResolveSpec | None = None) -> Link:
    """Resolve a link chain interactively.

    Supports going back to the previous interactive choice. Automatic single-choice
    steps and server-backup fallbacks are not exposed as prompts.
    """
    spec = spec or ResolveSpec()
    current = initial
    visited: set[str] = set()
    server_backups: list[Link] = []
    history: list[_ChoiceState] = []
    steps = 0

    while steps < spec.max_hops:
        steps += 1
        if current.url in visited:
            # If we looped after a bad branch, let the user go back when possible.
            if history:
                state = history.pop()
                current = state.current
                visited = set(state.visited)
                visited.discard(current.url)
                server_backups = list(state.server_backups)
                continue
            raise ScrapeError(current.url, "download links form a loop")
        visited.add(current.url)

        with status("Resolving link..."):
            page = await scraper.fetch_page(client, current.url, current.referer)

        if page.is_hls and spec.hls_policy != "allow":
            raise ScrapeError(page.url, "This server offers HLS streaming only. Choose a regular movie file.")
        if page.is_media:
            media_url = canonical_url(page.url) or page.url
            return Link(current.title, media_url, current.referer)

        choices = list(scraper.choices(page, spec.choice_selectors, spec.choice_selectors.junk_titles))
        pages = scraper.pages(page, spec.pagination_selector)
        if pages and choices:
            with status("Loading episode/choice pages..."):
                walked = await walk_choices(
                    client, scraper, cache, page, choices,
                    ChoiceWalkSpec(spec.choice_selectors, spec.pagination_selector),
                )
                seen = {c.url for c in choices}
                for c in walked:
                    if c.url not in seen:
                        choices.append(c)
                        seen.add(c.url)
        elif pages and not choices:
            with status("Loading episode/choice pages..."):
                choices = await walk_choices(
                    client, scraper, cache, page, [],
                    ChoiceWalkSpec(spec.choice_selectors, spec.pagination_selector),
                )

        choices = [c for c in choices if c.url != page.url and c.url not in visited]

        if not choices:
            # try server backups
            while server_backups and server_backups[-1].url in visited:
                server_backups.pop()
            if server_backups:
                current = server_backups.pop()
                continue
            if history:
                state = history.pop()
                current = state.current
                visited = set(state.visited)
                visited.discard(current.url)
                server_backups = list(state.server_backups)
                continue
            raise ScrapeError(page.url, "no release, quality, or server links found")

        if len(choices) == 1:
            current = choices[0]
            continue

        selected = await choose_link(
            "Choose release, quality or server:",
            choices,
            allow_back=bool(history),
        )
        if selected is None:
            if history:
                state = history.pop()
                current = state.current
                visited = set(state.visited)
                visited.discard(current.url)
                server_backups = list(state.server_backups)
                continue
            continue

        # Save state so the user can return to this choice.
        history.append(_ChoiceState(
            current=current,
            choices=list(choices),
            visited=set(visited),
            server_backups=list(server_backups),
        ))

        if spec.server_label_pattern and all(re.search(spec.server_label_pattern, link.title, re.I)
                                             for link in choices):
            server_backups.extend(reversed([link for link in choices if link.url != selected.url]))
        current = selected

    raise ScrapeError(initial.url, "too many resolution steps")


async def resolve_all(client: httpx.AsyncClient, scraper: Scraper, initial: Link,
                      spec: ResolveSpec | None = None, max_results: int = 500) -> list[Link]:
    """Non-interactive BFS over choices; useful for future index builders."""
    spec = spec or ResolveSpec()
    pending = [initial]
    visited = set()
    found = []
    while pending and len(found) < max_results:
        current = pending.pop(0)
        if current.url in visited:
            continue
        visited.add(current.url)
        page = await scraper.fetch_page(client, current.url, current.referer)
        if page.is_media and (not page.is_hls or spec.hls_policy == "allow"):
            media_url = canonical_url(page.url) or page.url
            found.append(Link(current.title, media_url, current.referer))
            continue
        for link in scraper.choices(page, spec.choice_selectors, spec.choice_selectors.junk_titles):
            if link.url not in visited:
                pending.append(link)
    return found