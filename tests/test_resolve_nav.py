import asyncio
import unittest
from unittest.mock import AsyncMock, patch

import httpx

from eiga_cli.api import Link, ResolveSpec, ScrapeError, Scraper, resolve_chain


class ResolveNavigationTests(unittest.TestCase):
    def test_explicit_back_returns_to_previous_choice(self):
        pages = {
            "https://start/": (None, [Link("Season 1", "https://s1/"), Link("Season 2", "https://s2/")]),
            "https://s1/": (None, [Link("A", "https://a/"), Link("B", "https://b/")]),
            "https://s2/": (None, [Link("C", "https://c/")]),
            "https://c/": ("media", []),
        }

        async def fake_fetch_page(self, client, url, referer=""):
            media, _choices = pages[url]
            return type("P", (), {"url": url, "is_hls": False, "is_media": media is not None})()

        responses = [
            Link("Season 1", "https://s1/"),  # first menu
            None,                             # back from second menu
            Link("Season 2", "https://s2/"),  # first menu again
        ]

        async def chooser(message, choices, labels=None, allow_back=False):
            _ = (message, choices, labels)
            # record allow_back expectations
            chooser.calls.append(allow_back)
            return responses.pop(0)

        chooser.calls = []

        with patch.object(Scraper, "fetch_page", new=fake_fetch_page), \
             patch.object(Scraper, "choices", new=lambda self, page, selectors, junk=(): pages[page.url][1]), \
             patch.object(Scraper, "pages", new=lambda self, page, selector, same_host=True: []), \
             patch("eiga_cli.api.resolve.choose_link", new=AsyncMock(side_effect=chooser)):
            result = asyncio.run(resolve_chain(httpx.AsyncClient(), Scraper(), cache=None,
                                               initial=Link("Start", "https://start/"), spec=ResolveSpec()))

        self.assertEqual(result.url, "https://c/")
        # first menu has no history, second does, third (after back) has no history
        self.assertEqual(chooser.calls, [False, True, False])

    def test_no_choices_raises(self):
        async def fake_fetch_page(self, client, url, referer=""):
            return type("P", (), {"url": "https://x/", "is_hls": False, "is_media": False})()

        with patch.object(Scraper, "fetch_page", new=fake_fetch_page), \
             patch.object(Scraper, "choices", new=lambda *a, **k: []), \
             patch.object(Scraper, "pages", new=lambda *a, **k: []):
            with self.assertRaises(ScrapeError):
                asyncio.run(resolve_chain(httpx.AsyncClient(), Scraper(), cache=None,
                                          initial=Link("Start", "https://x/"), spec=ResolveSpec()))


if __name__ == "__main__":
    unittest.main()
