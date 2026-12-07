from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Awaitable, Callable, Literal, Mapping
from urllib.parse import unquote, urlsplit

from bs4 import BeautifulSoup


@dataclass(frozen=True)
class Link:
    title: str
    url: str
    referer: str = ""


@dataclass
class Page:
    url: str
    soup: BeautifulSoup | None
    media_type: str = ""
    disposition: str = ""

    @property
    def is_hls(self) -> bool:
        return "mpegurl" in self.media_type or urlsplit(self.url).path.lower().endswith(".m3u8")

    @property
    def is_media(self) -> bool:
        if self.is_hls or self.media_type == "text/plain":
            return False
        if self.media_type in {"text/html", "application/xhtml+xml"}:
            return False
        path = unquote(urlsplit(self.url).path).lower()
        return self.media_type.startswith("video/") or self.media_type in {
            "application/octet-stream", "application/mp4", "application/vnd.apple.mpegurl",
            "application/x-mpegurl",
        } or path.endswith((".mp4", ".mkv", ".webm", ".avi", ".mov", ".m4v", ".m3u8"))


@dataclass(frozen=True)
class MediaRequest:
    url: str
    title: str = "Movie"
    referer: str = ""
    kind: Literal["media", "stream", "magnet"] = "media"
    fallbacks: tuple[str, ...] = ()
    headers: Mapping[str, str] = field(default_factory=dict)
    filename: str | None = None


@dataclass(frozen=True)
class RequestOptions:
    query: str | None = None
    year: str | None = None
    latest: bool = False
    download: bool = True


# Capability flags an extension may declare for its search provider. The
# explore engine only reads these flags; it never contains source-specific
# branches.
SEARCH_SUPPORTS = frozenset({"query", "year"})
SEARCH_YEAR_MODES = frozenset({"none", "text", "catalogue", "filter"})


@dataclass(frozen=True)
class SearchResult:
    """A single non-interactive search hit returned by a provider.

    ``source`` is the extension-owned display label (for example "Example");
    core renders it as ``[source] title`` and never invents one.
    """

    title: str
    url: str
    source: str
    referer: str = ""
    year: str | None = None
    kind: str | None = None
    score: float = 0.0


@dataclass(frozen=True)
class SearchProvider:
    """Registered search capability for one extension.

    ``search`` is an async callable ``(ctx, query, year) -> list[SearchResult]``.
    It must not prompt. ``resolve`` is an optional async callable
    ``(ctx, result) -> MediaRequest | None`` for sources with a custom
    release/stream flow; when absent, core falls back to ``resolve_chain``.
    """

    id: str
    search: Callable[..., Awaitable[list[SearchResult]]]
    supports: tuple[str, ...] = ("query",)
    year_mode: str = "none"
    aggregate: bool = False
    resolve: Callable[..., Awaitable[MediaRequest | None]] | None = None
    defaults: Mapping[str, Any] = field(default_factory=dict)
    extension_id: str = ""
