import asyncio
import time
import unittest

import httpx

from eiga_cli.api import CrawlSpec, Scraper, collect_catalogue


class CrawlConcurrencyTests(unittest.IsolatedAsyncioTestCase):
    async def test_concurrent_catalogue_preserves_order_and_limits_inflight(self):
        in_flight = 0
        max_in_flight = 0

        async def handler(request):
            nonlocal in_flight, max_in_flight
            in_flight += 1
            max_in_flight = max(max_in_flight, in_flight)
            await asyncio.sleep(0.05)
            page = request.url.params.get("page", "1")
            in_flight -= 1
            if page == "1":
                links = "".join(f'<a href="/item/{i}">Item {i}</a>' for i in range(1, 4))
                pages = "".join(f'<a href="https://example.invalid/list?page={i}">{i}</a>' for i in range(2, 7))
                return httpx.Response(200, text=f'<div class="f">{links}</div><div class="pagination">{pages}</div>')
            n = int(page)
            links = f'<a href="/item/{n}">Item {n}</a>'
            return httpx.Response(200, text=f'<div class="f">{links}</div>')

        transport = httpx.MockTransport(handler)
        async with httpx.AsyncClient(transport=transport) as client:
            started = time.monotonic()
            rows = await collect_catalogue(
                client, Scraper(), None, "https://example.invalid/list?page=1", "item",
                CrawlSpec(entry_selector='.f a[href]', pagination_selector='a[href]', concurrency=4, max_pages=20),
            )
            elapsed = time.monotonic() - started

        # First page's links come first; later pages contribute new URLs in discovered order.
        self.assertEqual([r.title for r in rows], ["Item 1", "Item 2", "Item 3", "Item 4", "Item 5", "Item 6"])
        self.assertEqual(len({r.url for r in rows}), 6)
        self.assertLessEqual(max_in_flight, 4)
        # 6 pages total: 1 + 5 pages in one concurrent wave should be much faster than sequential 0.3s
        self.assertLess(elapsed, 0.25)

    async def test_page_error_returns_partial_results_and_no_cache(self):
        async def handler(request):
            page = request.url.params.get("page", "1")
            if page == "2":
                return httpx.Response(503)
            if page == "1":
                return httpx.Response(200, text='''
                    <div class="f"><a href="/a">Alpha</a></div>
                    <div class="pagination">
                      <a href="https://example.invalid/list?page=2">2</a>
                      <a href="https://example.invalid/list?page=3">3</a>
                    </div>''')
            return httpx.Response(200, text='<div class="f"><a href="/c">Gamma</a></div>')

        class Cache:
            def __init__(self):
                self.saved = None
            def load(self, key): return None
            def save(self, key, rows): self.saved = rows

        cache = Cache()
        transport = httpx.MockTransport(handler)
        async def no_sleep(_):
            return None
        # Patch sleep to keep retry backoff from slowing this test.
        from unittest import mock
        with mock.patch("eiga_cli.api.fetch.asyncio.sleep", side_effect=no_sleep):
            async with httpx.AsyncClient(transport=transport) as client:
                rows = await collect_catalogue(client, Scraper(), cache, "https://example.invalid/list?page=1", None,
                                               CrawlSpec(entry_selector='.f a[href]', pagination_selector='a[href]', concurrency=2, max_pages=10))
        self.assertEqual({r.title for r in rows}, {"Alpha", "Gamma"})
        self.assertIsNone(cache.saved)


if __name__ == "__main__":
    unittest.main()
