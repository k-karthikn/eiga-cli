import unittest

from eiga_cli.utils import canonical_url, is_secure_url, secure_url

RAW_URL = (
    "https://media.example.com/files/Example 2026/Item (2026)/"
    "Item (2026) 1080p HD.mp4"
)
CANONICAL_URL = (
    "https://media.example.com/files/Example%202026/Item%20(2026)/"
    "Item%20(2026)%201080p%20HD.mp4"
)


class UtilsTests(unittest.TestCase):
    def test_secure_url_canonicalizes_paths_with_spaces(self):
        url = secure_url("https://media.example.com/page/", RAW_URL)
        self.assertEqual(url, CANONICAL_URL)
        self.assertTrue(is_secure_url(url))

    def test_canonical_url_normalizes_query_spaces(self):
        url = "https://example.com/search?q=hello world&x=1"
        self.assertEqual(canonical_url(url), "https://example.com/search?q=hello%20world&x=1")

    def test_canonical_url_normalizes_and_encodes_media_urls(self):
        self.assertEqual(canonical_url(RAW_URL), CANONICAL_URL)
