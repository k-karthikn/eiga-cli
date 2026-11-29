import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import certifi

from src.config import Config, _ssl_context


class ConfigTests(unittest.TestCase):
    def test_refresh_applies_new_domains_before_search_and_caches_them(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            local = root / "local.json"
            cache = root / "cache.json"
            local.write_text(json.dumps({
                "domains": {"redacted-source": "https://old.example", "redacted-source": "https://old-dub.example",
                            "redacted-source": "https://old-redacted-source.example"},
                "download_path": "~/Movies",
            }))
            remote = {"domains": {"redacted-source": "https://new.example", "redacted-source": "https://new-dub.example/",
                                  "redacted-source": "https://new-redacted-source.example"}}
            config = Config(local, cache, lambda _: json.dumps(remote).encode())
            self.assertTrue(config.fetch_config())
            self.assertEqual("https://new.example/home.html", config.redacted-source_home_endpoint)
            self.assertEqual("https://new-dub.example", config.redacted-source)
            self.assertEqual("https://new-redacted-source.example", config.redacted-source)
            self.assertEqual("~/Movies", config.download_path)
            offline = Config(local, cache, lambda _: (_ for _ in ()).throw(OSError("offline")))
            self.assertEqual("https://new.example", offline.redacted-source)
            self.assertEqual("https://old.example", json.loads(local.read_text())["domains"]["redacted-source"])
            self.assertEqual({"domains"}, set(json.loads(cache.read_text())))

    def test_invalid_update_never_replaces_last_good_cache(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            cache = root / "cache.json"
            cache.write_text(json.dumps({"domains": {
                "redacted-source": "https://good.example", "redacted-source": "https://good-dub.example",
                "redacted-source": "https://good-redacted-source.example"}}))
            config = Config(root / "missing.json", cache,
                            lambda _: b'{"domains":{"redacted-source":"http://bad.example"}}')
            self.assertFalse(config.fetch_config())
            self.assertEqual("https://good.example", config.redacted-source)
            self.assertEqual("https://good.example", json.loads(cache.read_text())["domains"]["redacted-source"])

    def test_ssl_context_always_loads_bundled_roots_and_then_platform_store(self):
        # Frozen builds may have no usable system CA store; the bundled
        # certifi roots must still be present, while custom local CAs are
        # retained by loading the platform store as well.
        context = mock.MagicMock()
        with mock.patch("src.config.ssl.create_default_context", return_value=context) as create:
            self.assertIs(context, _ssl_context())
            self.assertEqual(certifi.where(), create.call_args.kwargs["cafile"])
            context.load_default_certs.assert_called_once_with()

            context.load_default_certs.side_effect = OSError("no platform store")
            self.assertIs(context, _ssl_context())

    def test_local_settings_work_without_domain_fields(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            local = root / "local.json"
            local.write_text(json.dumps({"download_path": "~/Movies"}))
            config = Config(local, root / "cache.json")
            self.assertEqual("~/Movies", config.download_path)
            self.assertEqual("https://redacted-source.ski", config.redacted-source)

    def test_custom_endpoints_are_applied_and_templates_filled(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            local = root / "local.json"
            local.write_text(json.dumps({"endpoints": {
                "redacted-source_home": "/start.html",
                "redacted-source_atoz": "/all/",
                "redacted-source_by_year": "/year/{year}/",
                "redacted-source_by_letter": "/letter/{first}/",
                "dubbed_movies": "/localized-all/",
                "redacted-source_atoz_dubbed": "/localized/{first}/",
                "redacted-source_by_letter_dubbed": "/localized/letter/{first}",
                "redacted-source_by_year_dubbed": "/localized/{year}/",
                "redacted-source_english_movies": "/english/all/",
                "yts_search": "/find?q={query}",
            }}))
            config = Config(local, root / "cache.json")
        self.assertEqual("https://redacted-source.ski/start.html", config.redacted-source_home_endpoint)
        self.assertEqual("/year/2024/", config.endpoint("redacted-source_by_year", year="2024"))
        self.assertEqual("/letter/a/", config.endpoint("redacted-source_by_letter", first="a"))
        self.assertEqual("/localized/2025/", config.endpoint("redacted-source_by_year_dubbed", year="2025"))
        self.assertEqual("/localized/letter/a", config.endpoint("redacted-source_by_letter_dubbed", first="a"))
        self.assertEqual("/localized-all/", config.dubbed_movies_path)
        self.assertEqual("/english/all/", config.redacted-source_english_movies_path)
        self.assertEqual("/find?q=avatar+2009",
                         config.endpoint("yts_search", query="avatar+2009"))
        self.assertEqual("https://isaiidub.com/english/all/",
                         config.redacted-source_english_movies_endpoint)

    def test_missing_and_invalid_endpoints_fall_back_to_defaults(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            local = root / "local.json"
            local.write_text(json.dumps({"endpoints": {
                "redacted-source_atoz": "not-a-path",
                "dubbed_movies": 42,
                "redacted-source_english_movies": "not-a-path",
                "yts_search": 42,
            }}))
            config = Config(local, root / "cache.json")
        self.assertEqual("/localized-atoz-movies/", config.redacted-source_atoz_path)
        self.assertEqual("/localized-localized-movies/", config.dubbed_movies_path)
        self.assertEqual("/localized-movies/{first}/", config.redacted-source_by_letter_path)
        self.assertEqual("/localized-atoz-localized-movies/{first}",
                         config.redacted-source_by_letter_dubbed_path)
        self.assertEqual("/movie/hollywood-movies-in-english/",
                         config.redacted-source_english_movies_path)
        self.assertEqual("https://isaiidub.com/movie/hollywood-movies-in-english/",
                         config.redacted-source_english_movies_endpoint)
        self.assertEqual("/search?q={query}", config.yts_search_path)

    def test_builtin_remote_url_is_used_even_if_local_config_url_differs(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            local = root / "local.json"
            local.write_text(json.dumps({
                "config_url": "https://attacker.example/config.json",
            }))
            requested = []
            config = Config(local, root / "cache.json",
                            lambda url: (requested.append(url), b'{"domains":{}}')[1])
            config.fetch_config()
        self.assertEqual([config.config_url], requested)
        self.assertIn("raw.githubusercontent.com", config.config_url)


if __name__ == "__main__":
    unittest.main()
