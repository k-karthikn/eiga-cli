import json
import tempfile
import unittest
from pathlib import Path

from eiga_cli.api import SearchProvider, SearchResult
from eiga_cli.extensions.loader import api_compatible, load_extensions
from eiga_cli.extensions.registry import ExtensionRegistry
from eiga_cli.api.errors import ExtensionError


async def _search(ctx, query, year):
    return [SearchResult(title="Example", url="https://example.invalid/v", source="Demo")]


class SearchResultTests(unittest.TestCase):
    def test_defaults_are_neutral(self):
        result = SearchResult(title="Title", url="https://example.invalid/a", source="Demo")
        self.assertEqual(result.referer, "")
        self.assertIsNone(result.year)
        self.assertIsNone(result.kind)
        self.assertEqual(result.score, 0.0)

    def test_is_separate_from_link(self):
        # SearchResult intentionally carries metadata that Link does not.
        result = SearchResult("Title", "https://example.invalid/a", "Demo", year="2024")
        self.assertEqual(result.year, "2024")


class SearchProviderRegistrationTests(unittest.TestCase):
    def test_defaults_and_store(self):
        registry = ExtensionRegistry()
        provider = registry.add_search_provider("demo", _search)
        self.assertIsInstance(provider, SearchProvider)
        self.assertEqual(provider.supports, ("query",))
        self.assertEqual(provider.year_mode, "none")
        self.assertFalse(provider.aggregate)
        self.assertIsNone(provider.resolve)
        self.assertEqual(dict(provider.defaults), {})
        self.assertIs(registry.search_providers["demo"], provider)

    def test_accepts_all_capability_flags(self):
        registry = ExtensionRegistry()

        async def resolve(ctx, result):
            return None

        provider = registry.add_search_provider(
            "demo", _search, supports=("query", "year"), year_mode="catalogue",
            aggregate=True, resolve=resolve, defaults={"mode": "default"})
        self.assertEqual(provider.supports, ("query", "year"))
        self.assertEqual(provider.year_mode, "catalogue")
        self.assertTrue(provider.aggregate)
        self.assertIs(provider.resolve, resolve)
        self.assertEqual(provider.defaults, {"mode": "default"})

    def test_duplicate_id_is_rejected(self):
        registry = ExtensionRegistry()
        registry.add_search_provider("demo", _search)
        with self.assertRaises(ExtensionError):
            registry.add_search_provider("demo", _search)

    def test_invalid_id_is_rejected(self):
        registry = ExtensionRegistry()
        for bad in ("", "../bad", "Upper", "bad id"):
            with self.subTest(bad=bad), self.assertRaises(ExtensionError):
                registry.add_search_provider(bad, _search)

    def test_invalid_capabilities_are_rejected(self):
        registry = ExtensionRegistry()
        with self.assertRaises(ExtensionError):
            registry.add_search_provider("demo", _search, supports=("query", "metadata"))
        with self.assertRaises(ExtensionError):
            registry.add_search_provider("demo", _search, supports="query")
        with self.assertRaises(ExtensionError):
            registry.add_search_provider("demo", _search, year_mode="guess")
        with self.assertRaises(ExtensionError):
            registry.add_search_provider("demo", _search, defaults=["mode"])

    def test_non_callables_are_rejected(self):
        registry = ExtensionRegistry()
        with self.assertRaises(ExtensionError):
            registry.add_search_provider("demo", "search")
        with self.assertRaises(ExtensionError):
            registry.add_search_provider("demo", _search, resolve="resolve")

    def test_providers_are_separate_from_commands(self):
        registry = ExtensionRegistry()
        registry.add_command(name="demo", help="x", configure=lambda parser: None,
                             handler=lambda ctx, args: None)
        registry.add_search_provider("demo", _search)
        self.assertIn("demo", registry.commands)
        self.assertIn("demo", registry.search_providers)

    def test_explore_is_reserved(self):
        registry = ExtensionRegistry()
        with self.assertRaises(ExtensionError):
            registry.add_command(name="explore", help="x",
                                 configure=lambda parser: None,
                                 handler=lambda ctx, args: None)


class ApiVersionTests(unittest.TestCase):
    def test_old_and_new_ranges_are_compatible_with_1_1(self):
        self.assertTrue(api_compatible(">=1.0,<2.0", "1.1"))
        self.assertTrue(api_compatible(">=1.1,<2.0", "1.1"))
        self.assertTrue(api_compatible("1.x", "1.1"))
        self.assertTrue(api_compatible("1.1", "1.1"))
        self.assertFalse(api_compatible(">=1.2,<2.0", "1.1"))
        self.assertFalse(api_compatible(">=2.0,<3.0", "1.1"))
        self.assertFalse(api_compatible("1.0", "1.1"))

    def test_extension_can_register_provider_on_load(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            extension = root / "demo"
            module_dir = extension / "eiga_ext_demo_provider"
            module_dir.mkdir(parents=True)
            (extension / "eiga-extension.json").write_text(json.dumps({
                "schema_version": 1,
                "id": "demo",
                "name": "Demo",
                "version": "0.2.0",
                "api": ">=1.1,<2.0",
                "description": "Demo",
                "module": "eiga_ext_demo_provider",
            }), encoding="utf-8")
            (module_dir / "__init__.py").write_text(
                "from eiga_cli.api import SearchResult\n"
                "async def search(ctx, query, year):\n"
                "    return [SearchResult('x', 'https://example.invalid/x', 'Demo')]\n"
                "def register(registry):\n"
                "    registry.add_search_provider('demo', search)\n",
                encoding="utf-8",
            )
            result = load_extensions(root)
            self.assertEqual([e.status for e in result.extensions], ["ok"])
            self.assertIn("demo", result.registry.search_providers)


if __name__ == "__main__":
    unittest.main()
