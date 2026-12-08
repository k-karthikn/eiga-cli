"""Bounded HTTP fetching and HTML traversal."""

import asyncio
import email.utils
import html
import random
import re
from datetime import datetime, timezone
from urllib.parse import parse_qs, urlencode, urlsplit

import httpx
from bs4 import BeautifulSoup

from ..logger import Logger
from ..utils import is_valid, secure_url
from .errors import ScrapeError
from .source import ChoiceSelectors, LatestSelectors
from .types import Link, Page


class Scraper:
    PAGE_LIMIT = 2_000_000
    REDIRECT_LIMIT = 10
    TRANSIENT_STATUS = {429, 500, 502, 503, 504, 520, 521, 522, 523, 524}
    RETRY_ATTEMPTS = 3
    RETRY_BASE_DELAY = 0.5
    RETRY_MAX_DELAY = 8.0

    async def fetch_page(self, client: httpx.AsyncClient, url: str, referer: str = "") -> Page:
        if secure_url(url, url) is None:
            raise ScrapeError(url, "only HTTPS source links are supported")
        last_exc: Exception | None = None
        for attempt in range(self.RETRY_ATTEMPTS):
            try:
                return await self._fetch_once(client, url, referer)
            except (httpx.HTTPError, UnicodeError) as exc:
                last_exc = exc
                retryable = self._is_retryable(exc)
                has_more = attempt < (self.RETRY_ATTEMPTS - 1)
                if retryable and has_more:
                    delay = self._retry_delay(exc, attempt)
                    Logger.log(f"Retrying {url} after transient error ({self._error_reason(exc)}) in {delay:.2f}s")
                    await asyncio.sleep(delay)
                    continue
                reason = self._error_reason(exc)
                Logger.log(f"Fetch failed: {url}: {reason}")
                raise ScrapeError(url, reason) from exc
        if last_exc is not None:  # pragma: no cover - defensive
            raise ScrapeError(url, self._error_reason(last_exc)) from last_exc
        raise AssertionError("unreachable")

    def _is_retryable(self, exc: Exception) -> bool:
        if isinstance(exc, httpx.TransportError):
            return True
        if isinstance(exc, httpx.HTTPStatusError):
            return exc.response.status_code in self.TRANSIENT_STATUS
        return False

    def _error_reason(self, exc: Exception) -> str:
        if isinstance(exc, httpx.HTTPStatusError):
            status = exc.response.status_code
            text = str(exc).strip() or f"HTTP {status}"
            return text
        return str(exc).strip() or type(exc).__name__

    def _retry_delay(self, exc: Exception, attempt: int) -> float:
        delay = min(self.RETRY_MAX_DELAY, self.RETRY_BASE_DELAY * (2 ** attempt))
        if isinstance(exc, httpx.HTTPStatusError):
            retry_after = self._retry_after_seconds(exc.response)
            if retry_after is not None:
                delay = max(delay, retry_after)
        # small jitter to avoid thundering herd, but keep bounded
        delay = min(self.RETRY_MAX_DELAY, delay + random.uniform(0, 0.25))
        return max(0.1, delay)

    @staticmethod
    def _retry_after_seconds(response: httpx.Response) -> float | None:
        value = response.headers.get("Retry-After")
        if not value:
            return None
        value = value.strip()
        if value.isdigit():
            return min(float(value), Scraper.RETRY_MAX_DELAY)
        try:
            parsed = email.utils.parsedate_to_datetime(value)
        except (TypeError, ValueError, IndexError):
            return None
        if parsed is None:
            return None
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        now = datetime.now(timezone.utc)
        seconds = (parsed - now).total_seconds()
        if seconds <= 0:
            return None
        return min(seconds, Scraper.RETRY_MAX_DELAY)

    async def _fetch_once(self, client: httpx.AsyncClient, url: str, referer: str) -> Page:
        headers = {"Referer": referer} if referer else None
        current = url
        for _ in range(self.REDIRECT_LIMIT):
            async with client.stream("GET", current, headers=headers,
                                     follow_redirects=False) as response:
                if response.is_redirect:
                    target = secure_url(str(response.url), response.headers.get("location", ""))
                    if target is None:
                        raise ScrapeError(current, "source redirected to an insecure or missing URL")
                    if Page(target, None).is_media:
                        return Page(target, None)
                    current = target
                    continue
                response.raise_for_status()
                final_url = str(response.url)
                canonical = secure_url(final_url, final_url)
                if canonical is None:
                    raise ScrapeError(url, "source redirected to an insecure URL")
                final_url = canonical
                media_type = response.headers.get("content-type", "").split(";", 1)[0].lower()
                page = Page(final_url, None, media_type,
                            response.headers.get("content-disposition", ""))
                if page.is_media:
                    return page
                chunks = bytearray()
                async for chunk in response.aiter_bytes():
                    chunks.extend(chunk)
                    if len(chunks) > self.PAGE_LIMIT:
                        raise ScrapeError(url, "page exceeds 2 MB")
                encoding = response.encoding or "utf-8"
                page.soup = BeautifulSoup(chunks.decode(encoding, errors="replace"), "lxml")
                return page
        raise ScrapeError(url, "too many HTTP redirects")

    @staticmethod
    def links(page: Page, selector: str, junk_titles=()) -> list[Link]:
        if page.soup is None:
            return []
        found = {}
        for anchor in page.soup.select(selector):
            url = secure_url(page.url, anchor.get("href", ""))
            title = anchor.get_text(" ", strip=True)
            if url and url != page.url and is_valid(title, anchor.get("href", ""), junk_titles):
                found.setdefault(url, Link(title, url, page.url))
        return list(found.values())

    def entries(self, page: Page, selector: str = "a[href]",
                junk_titles=()) -> list[Link]:
        if not selector:
            return []
        return [link for link in self.links(page, selector, junk_titles)
                if link.title.casefold() not in {"sms", "facebook", "twitter", "whatsapp", "share"}]

    def pages(self, page: Page, selector: str = "a[href]",
              same_host: bool = True) -> list[str]:
        if page.soup is None or not selector:
            return []
        host = urlsplit(page.url).hostname
        found = {}
        for anchor in page.soup.select(selector):
            url = secure_url(page.url, anchor.get("href", ""))
            title = anchor.get_text(" ", strip=True).casefold()
            query = parse_qs(urlsplit(url).query) if url else {}
            is_page = (title.isdigit() or title in {"next", "previous", "prev", "»", "«"}
                       or "next" in anchor.get("rel", []) or "page" in query)
            if not url or not is_page:
                continue
            if same_host and urlsplit(url).hostname != host:
                continue
            found[url] = None
        return list(found)

    def choices(self, page: Page, spec: ChoiceSelectors | None = None,
                junk_titles=()) -> list[Link]:
        spec = spec or ChoiceSelectors()
        junk = tuple(junk_titles) or tuple(spec.junk_titles)
        if page.soup is None:
            return []
        if spec.downloads:
            downloads = []
            for link in self.links(page, spec.downloads, junk):
                if spec.watch_title_pattern and re.search(spec.watch_title_pattern, link.title, re.I):
                    continue
                downloads.append(link)
            if downloads:
                return downloads
        if spec.entries:
            folders = self.entries(page, spec.entries, junk)
            if folders:
                return folders

        found: dict[str, Link] = {}

        def add(raw: str | None, title: str) -> None:
            url = secure_url(page.url, html.unescape(raw or ""))
            if url and url != page.url:
                found.setdefault(url, Link(title.strip() or "Download link", url, page.url))

        for anchor in page.soup.select(spec.generic_links):
            add(anchor.get("href"), anchor.get_text(" ", strip=True) or anchor.get("aria-label", ""))
        for anchor in page.soup.select("a[href]"):
            title = anchor.get_text(" ", strip=True)
            href = anchor.get("href", "")
            if re.search(r"download|server|quality|get link|get url|continue|click here|720p|1080p|360p|\.mp4|\.mkv|\.m3u8|/file/", title + " " + href, re.I):
                add(href, title or anchor.get("aria-label", ""))
        if found:
            return list(found.values())

        for media in page.soup.select("video[src], source[src]"):
            add(media.get("src"), "Video stream")
        for meta in page.soup.select("meta[property='og:video'][content], meta[property='og:video:url'][content]"):
            add(meta.get("content"), "Video stream")
        for form in page.soup.select("form[action]"):
            label = form.get_text(" ", strip=True)
            action = form.get("action", "")
            if (form.get("method", "get").casefold() == "get" and
                    re.search(r"download|server|file|continue|get link", label + " " + action, re.I)):
                fields = [(item.get("name"), item.get("value", ""))
                          for item in form.select("input[type='hidden'][name]")]
                query = urlencode(fields)
                add(action + (("&" if "?" in action else "?") + query if query else ""),
                    label or "Continue")
        for element in page.soup.select("[data-url], [data-href], [onclick]"):
            add(element.get("data-url") or element.get("data-href"),
                element.get_text(" ", strip=True) or "Continue")
            onclick = element.get("onclick", "")
            match = re.search(r"(?:location(?:\.href)?\s*=|location\.(?:assign|replace)\(|window\.open\()\s*['\"]([^'\"]+)", onclick)
            if match:
                add(match.group(1), element.get_text(" ", strip=True) or "Continue")
        for meta in page.soup.select("meta[http-equiv]"):
            if meta.get("http-equiv", "").casefold() == "refresh":
                match = re.search(r"url\s*=\s*['\"]?([^'\";]+)", meta.get("content", ""), re.I)
                if match:
                    add(match.group(1).strip(), "Continue")
        for script in page.soup.select("script:not([src])"):
            source = script.string or ""
            for match in re.finditer(r"(?:location(?:\.href)?\s*=|location\.(?:assign|replace)\(|window\.open\()\s*['\"]([^'\"]+)", source[:100_000]):
                add(match.group(1), "Continue")
        if found:
            return list(found.values())

        for frame in page.soup.select("iframe[src]"):
            add(frame.get("src"), "Embedded player")
        return list(found.values())

    def latest(self, page: Page, spec: LatestSelectors | None = None) -> list[Link]:
        spec = spec or LatestSelectors()
        if page.soup is None or not spec.card:
            return []
        found = {}
        for card in page.soup.select(spec.card):
            title_node = card.select_one(spec.title) if spec.title else None
            anchors = card.select(spec.link) if spec.link else []
            anchor = None
            wanted = (spec.link_text or "").casefold()
            for item in anchors:
                text = item.get_text(" ", strip=True).casefold()
                if wanted and text == wanted:
                    anchor = item
                    break
                if not wanted:
                    anchor = item
                    break
            if anchor is None and anchors:
                anchor = anchors[0]
            if title_node is None or anchor is None:
                continue
            url = secure_url(page.url, anchor.get("href", ""))
            if url:
                found.setdefault(url, Link(title_node.get_text(" ", strip=True), url, page.url))
        return list(found.values())
