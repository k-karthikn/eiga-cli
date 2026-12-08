import json
import tempfile
import unittest
from pathlib import Path

from eiga_cli.config import Config


class CoreConfigTests(unittest.TestCase):
    def test_loads_v2_config_and_resolves_relative_extensions_dir(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            cfg = root / "config" / "config.json"
            cfg.parent.mkdir(parents=True)
            cfg.write_text(json.dumps({
                "schema_version": 2,
                "extensions_dir": "../sample-extensions",
                "download_path": "~/Videos",
                "headers": {"User-Agent": "x"},
                "cache_ttl_seconds": 60,
                "extensions": {"demo": {"enabled": True}}
            }), encoding="utf-8")
            config = Config(config_path=cfg, cache_dir=root / "cache")
            self.assertEqual(config.download_path, "~/Videos")
            self.assertEqual(config.headers["User-Agent"], "x")
            self.assertEqual(config.core.cache_ttl_seconds, 60)
            self.assertEqual(config.extension_settings("demo"), {"enabled": True})
            self.assertTrue(str(config.core.extensions_dir).endswith("sample-extensions"))

    def test_legacy_keys_are_ignored(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            cfg = root / "config.json"
            cfg.write_text(json.dumps({
                "domains": {"example": "https://x.example"},
                "endpoints": {"home": "/"},
                "download_path": "~/D"
            }), encoding="utf-8")
            config = Config(config_path=cfg, cache_dir=root / "cache")
            self.assertEqual(config.download_path, "~/D")
            self.assertIsNotNone(config.core.extensions_dir)

    def test_search_limits_have_safe_defaults_and_allow_unlimited(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            cfg = root / "config.json"
            cfg.write_text(json.dumps({"schema_version": 2}), encoding="utf-8")
            config = Config(config_path=cfg, cache_dir=root / "cache")
            self.assertEqual(config.core.search_per_source, 50)
            self.assertEqual(config.core.search_max_results, 200)

            cfg.write_text(json.dumps({
                "schema_version": 2,
                "search": {"per_source": 0, "max_results": None}
            }), encoding="utf-8")
            config = Config(config_path=cfg, cache_dir=root / "cache")
            self.assertIsNone(config.core.search_per_source)
            self.assertIsNone(config.core.search_max_results)

            cfg.write_text(json.dumps({
                "schema_version": 2,
                "search": {"per_source": -1, "max_results": "wat"}
            }), encoding="utf-8")
            config = Config(config_path=cfg, cache_dir=root / "cache")
            self.assertEqual(config.core.search_per_source, 50)
            self.assertEqual(config.core.search_max_results, 200)


if __name__ == "__main__":
    unittest.main()
