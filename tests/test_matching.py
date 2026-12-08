import unittest

from eiga_cli.api import Link, match_score, matches, normalize_text
from eiga_cli.api.crawl import CrawlSpec, collect_catalogue
from eiga_cli.api.fetch import Scraper

import httpx


class MatchingTests(unittest.TestCase):
    def test_normalize_text(self):
        self.assertEqual(normalize_text("Spider-Man: Brand New Day!"), "spider man brand new day")

    def test_compact_match_spiderman(self):
        self.assertTrue(matches("Spider-Man (2002)", "spiderman"))
        self.assertTrue(matches("Spider Man (2002)", "spiderman"))
        self.assertTrue(matches("Spiderman (2002)", "spider man"))

    def test_all_tokens_match_reordered_phrase(self):
        self.assertTrue(matches("Spider Man Brand New Day", "spider brand new day"))

    def test_typo_match_is_conservative(self):
        self.assertTrue(matches("Spider-Man", "spidrman"))
        self.assertFalse(matches("Spider-Man", "batman"))
        self.assertFalse(matches("Superman", "spidrman"))

    def test_strict_mode_restores_substring_behavior(self):
        self.assertFalse(matches("Spider-Man", "spiderman", mode="strict"))
        self.assertTrue(matches("Spider-Man", "spider", mode="strict"))
        self.assertFalse(matches("Spider Man Brand New Day", "spider brand new day", mode="strict"))

    def test_stopwords_do_not_match_unrelated_titles(self):
        self.assertFalse(matches("The Batman (2022)", "of the"))
        self.assertFalse(matches("Avatar", "the"))

    def test_year_tokens_can_participate(self):
        self.assertTrue(matches("Spider-Man Brand New Day (2026)", "spiderman 2026"))

    def test_unicode_is_normalized(self):
        self.assertTrue(matches("Pokémon", "pokemon"))

    def test_ranking_prefers_exact_then_compact_then_token(self):
        exact = match_score("Spider-Man", "spider man")
        compact = match_score("Spiderman", "spider man")
        token = match_score("Spider Man Brand New Day", "spider brand new day")
        self.assertIsNotNone(exact)
        self.assertIsNotNone(compact)
        self.assertIsNotNone(token)
        self.assertGreater(exact[0], token[0])
        self.assertGreater(compact[0], token[0])


class CatalogueMatchingTests(unittest.IsolatedAsyncioTestCase):
    async def test_collect_catalogue_filters_cached_results_with_smart_match(self):
        calls = 0

        async def handler(request):
            nonlocal calls
            calls += 1
            return httpx.Response(200, text="""
                <div class="f"><a href="/spider-man-brand-new-day/">Spider Man Brand New Day (2026)</a></div>
                <div class="f"><a href="/batman/">The Batman (2022)</a></div>
            """)

        class FakeCache:
            def __init__(self):
                self.saved = None

            def load(self, key):
                return None

            def save(self, key, rows):
                self.saved = list(rows)

        cache = FakeCache()
        transport = httpx.MockTransport(handler)
        async with httpx.AsyncClient(transport=transport) as client:
            scraper = Scraper()
            rows = await collect_catalogue(client, scraper, cache, "https://example.invalid/list",
                                           query="spider brand new day",
                                           spec=CrawlSpec(entry_selector="a[href]"))
            self.assertEqual([row.title for row in rows], ["Spider Man Brand New Day (2026)"])
            self.assertEqual(calls, 1)

            # Cache hit path should use the same matcher.
            cache.load = lambda key: cache.saved
            rows_cached = await collect_catalogue(client, scraper, cache, "https://example.invalid/list",
                                                  query="spiderman",
                                                  spec=CrawlSpec(entry_selector="a[href]"))
        self.assertEqual([row.title for row in rows_cached], ["Spider Man Brand New Day (2026)"])
        self.assertEqual(calls, 1)

    async def test_collect_catalogue_strict_mode_keeps_old_behavior(self):
        async def handler(request):
            return httpx.Response(200, text="""
                <div class="f"><a href="/spider-man/">Spider-Man (2002)</a></div>
            """)

        transport = httpx.MockTransport(handler)
        async with httpx.AsyncClient(transport=transport) as client:
            rows = await collect_catalogue(client, Scraper(), None, "https://example.invalid/list",
                                           query="spiderman", spec=CrawlSpec(match_mode="strict"))
        self.assertEqual(rows, [])


if __name__ == "__main__":
    unittest.main()
