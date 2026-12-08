from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence


@dataclass(frozen=True)
class ChoiceSelectors:
    """Selectors used by the generic release/quality/server resolver.

    Defaults are intentionally generic/empty. Source-specific selectors should be
    supplied by extensions.
    """

    downloads: str = ""
    entries: str = ""
    generic_links: str = ("a[download][href], a.download[href], a[class*='download'][href], "
                          "a[class*='server'][href], .download a[href], .server a[href], "
                          "a.btn[href], a.button[href]")
    junk_titles: Sequence[str] = ()
    watch_title_pattern: str = ""


@dataclass(frozen=True)
class LatestSelectors:
    """Selectors for extracting latest/catalogue cards from a listing page.

    Defaults are intentionally neutral. Source-specific selectors should be
    supplied by extensions.
    """

    card: str = ""
    title: str = ""
    link: str = "a[href]"
    link_text: str = ""
