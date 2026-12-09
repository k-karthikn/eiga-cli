import io
import json
import tempfile
import unittest
import uuid
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from eiga_cli.app import (_format_coverage, _is_explore_invocation, main)
from eiga_cli.extensions.registry import ExtensionRegistry
from eiga_cli.explore import TaskOutcome


def write_provider_extension(root: Path, ext_id: str = "demo", *, name: str = "Demo",
                             results: list[tuple[str, str]] | None = None,
                             aggregate: bool = False, fail: bool = False,
                             resolve: bool = True, title_template: str | None = None) -> Path:
    results = results or [("Spider Man", "https://example.invalid/spider")]
    module = f"eiga_ext_{ext_id}_{uuid.uuid4().hex}"
    extension = root / ext_id
    module_dir = extension / module
    module_dir.mkdir(parents=True)
    (extension / "eiga-extension.json").write_text(json.dumps({
        "schema_version": 1,
        "id": ext_id,
        "name": name,
        "version": "0.2.0",
        "api": ">=1.1,<2.0",
        "description": f"{name} provider",
        "module": module,
    }), encoding="utf-8")
    if title_template:
        result_lines = ",\n".join(
            f"        SearchResult(title_query, {url!r}, {name!r})" for _title, url in results
        )
    else:
        result_lines = ",\n".join(
            f"        SearchResult({title!r}, {url!r}, {name!r})" for title, url in results
        )
    title_expr = f'f"{title_template}"' if title_template else "query"
    failure = '    raise RuntimeError("provider failed")\n' if fail else "    pass\n"
    resolve_code = (
        "async def resolve_result(context, result):\n"
        "    return MediaRequest(url=result.url, title=result.title)\n"
    ) if resolve else "resolve_result = None\n"
    (module_dir / "__init__.py").write_text(
        "from eiga_cli.api import MediaRequest, SearchResult\n"
        "\n"
        "async def search(context, query, year):\n"
        f"{failure}"
        f"    title_query = {title_expr}\n"
        "    return [\n"
        f"{result_lines}\n"
        "    ]\n"
        "\n"
        f"{resolve_code}"
        "\n"
        "def register(registry):\n"
        f"    registry.add_search_provider({ext_id!r}, search, supports=('query', 'year'), "
        f"aggregate={aggregate!r}, resolve=resolve_result)\n",
        encoding="utf-8",
    )
    return extension


def config_for(root: Path, ext_root: Path) -> Path:
    cfg = root / "config.json"
    cfg.write_text(json.dumps({"schema_version": 2, "extensions_dir": str(ext_root)}),
                   encoding="utf-8")
    return cfg


class RoutingDecisionTests(unittest.TestCase):
    def test_search_without_command_routes_to_explore(self):
        registry = ExtensionRegistry()
        registry.add_command(name="demo", help="x", configure=lambda p: None,
                             handler=lambda ctx, args: None)
        self.assertTrue(_is_explore_invocation(["-s", "spider"], registry))
        self.assertTrue(_is_explore_invocation(["-y", "2002", "-s", "spider"], registry))
        self.assertTrue(_is_explore_invocation(["explore", "-s", "spider"], registry))

    def test_named_command_is_not_explore(self):
        registry = ExtensionRegistry()
        registry.add_command(name="demo", help="x", configure=lambda p: None,
                             handler=lambda ctx, args: None)
        self.assertFalse(_is_explore_invocation(["demo", "-s", "spider"], registry))
        self.assertFalse(_is_explore_invocation([], registry))

    def test_query_equal_to_a_command_or_alias_still_routes_to_explore(self):
        """A one-word search is not the command that happens to share its name."""
        registry = ExtensionRegistry()
        registry.add_command(name="catalog", aliases=("gallery",), help="x",
                             configure=lambda p: None, handler=lambda ctx, args: None)
        registry.add_command(name="video", help="x", configure=lambda p: None,
                             handler=lambda ctx, args: None)
        self.assertTrue(_is_explore_invocation(["-s", "gallery"], registry))
        self.assertTrue(_is_explore_invocation(["-y", "2024", "-s", "gallery"], registry))
        self.assertTrue(_is_explore_invocation(["-s", "video"], registry))
        # The command still owns a flag that follows it.
        self.assertFalse(_is_explore_invocation(["gallery", "-s", "x"], registry))
        self.assertFalse(_is_explore_invocation(["video", "-s", "x"], registry))

    def test_coverage_format_marks_ok_timeout_and_error(self):
        line = _format_coverage([
            TaskOutcome("A", [object()], None, False),
            TaskOutcome("B", [], "timed out", True),
            TaskOutcome("C", [], "boom", False),
        ])
        self.assertIn("✓ A 1", line)
        self.assertIn("✗ B (timeout)", line)
        self.assertIn("✗ C (error)", line)


class ExploreMainTests(unittest.TestCase):
    def test_search_without_command_uses_provider_and_media_path(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            ext_root = root / "exts"
            write_provider_extension(ext_root)
            cfg = config_for(root, ext_root)
            with patch("eiga_cli.config._default_config_path", return_value=cfg), \
                 patch("eiga_cli.config._default_cache_dir", return_value=root / "cache"), \
                 patch("eiga_cli.app.Media") as media_cls, \
                 redirect_stdout(io.StringIO()) as out:
                media_cls.return_value.process.return_value = True
                code = main(["-s", "spider"])
            self.assertEqual(0, code)
            media_cls.return_value.process.assert_called_once_with(True)
            self.assertIn("Demo", out.getvalue())

    def test_year_is_passed_only_to_year_capable_providers(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            ext_root = root / "exts"
            write_provider_extension(ext_root, title_template="{query}|{year if year else 'none'}")
            cfg = config_for(root, ext_root)
            with patch("eiga_cli.config._default_config_path", return_value=cfg), \
                 patch("eiga_cli.config._default_cache_dir", return_value=root / "cache"), \
                 patch("eiga_cli.app.Media") as media_cls, \
                 redirect_stdout(io.StringIO()):
                media_cls.return_value.process.return_value = True
                code = main(["-s", "spider", "-y", "2002"])
            self.assertEqual(0, code)
            title = media_cls.call_args.args[1]
            self.assertIn("2002", title)

    def test_aggregate_provider_is_skipped(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            ext_root = root / "exts"
            write_provider_extension(ext_root, aggregate=True)
            cfg = config_for(root, ext_root)
            with patch("eiga_cli.config._default_config_path", return_value=cfg), \
                 patch("eiga_cli.config._default_cache_dir", return_value=root / "cache"), \
                 redirect_stdout(io.StringIO()) as out:
                code = main(["-s", "spider"])
            self.assertEqual(1, code)
            self.assertIn("do not expose", out.getvalue())

    def test_failing_provider_shows_error_note_and_partial_results(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            ext_root = root / "exts"
            write_provider_extension(ext_root, ext_id="good", name="Good")
            write_provider_extension(ext_root, ext_id="bad", name="Bad", fail=True)
            cfg = config_for(root, ext_root)
            with patch("eiga_cli.config._default_config_path", return_value=cfg), \
                 patch("eiga_cli.config._default_cache_dir", return_value=root / "cache"), \
                 patch("eiga_cli.app.Media") as media_cls, \
                 redirect_stdout(io.StringIO()) as out:
                media_cls.return_value.process.return_value = True
                code = main(["-s", "spider"])
            self.assertEqual(0, code)
            self.assertIn("Good", out.getvalue())
            self.assertIn("✗ Bad (error)", out.getvalue())
            self.assertIn("provider failed", out.getvalue())

    def test_zero_extensions_shows_install_hint(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            cfg = config_for(root, root / "missing")
            with patch("eiga_cli.config._default_config_path", return_value=cfg), \
                 patch("eiga_cli.config._default_cache_dir", return_value=root / "cache"), \
                 redirect_stdout(io.StringIO()) as out:
                code = main(["--no-extensions", "-s", "spider"])
            self.assertEqual(1, code)
            self.assertIn("eiga extensions install", out.getvalue())

    def test_flat_labels_use_source_prefix(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            ext_root = root / "exts"
            write_provider_extension(ext_root)
            cfg = config_for(root, ext_root)
            with patch("eiga_cli.config._default_config_path", return_value=cfg), \
                 patch("eiga_cli.config._default_cache_dir", return_value=root / "cache"), \
                 patch("eiga_cli.app.Media") as media_cls, \
                 patch("sys.stdin.isatty", return_value=True), \
                 patch("eiga_cli.app.choose_search_result") as picker, \
                 redirect_stdout(io.StringIO()):
                media_cls.return_value.process.return_value = True
                picker.side_effect = lambda message, results, labels: results[0]
                code = main(["-s", "spider"])
            self.assertEqual(0, code)
            self.assertEqual(picker.call_args.kwargs["labels"], ["[Demo] Spider Man"])

    def test_picker_receives_result_beyond_old_15_item_cap(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            ext_root = root / "exts"
            results = [(f"Spider-Man {i}", f"https://example.invalid/{i}") for i in range(19)]
            results.append(("Spider-Man: Brand New Day (2026)", "https://example.invalid/2026"))
            write_provider_extension(ext_root, name="SourceC", results=results)
            cfg = config_for(root, ext_root)
            with patch("eiga_cli.config._default_config_path", return_value=cfg), \
                 patch("eiga_cli.config._default_cache_dir", return_value=root / "cache"), \
                 patch("eiga_cli.app.Media") as media_cls, \
                 patch("sys.stdin.isatty", return_value=True), \
                 patch("eiga_cli.app.choose_search_result") as picker, \
                 redirect_stdout(io.StringIO()) as out:
                media_cls.return_value.process.return_value = True
                picker.side_effect = lambda message, results, labels: results[-1]
                code = main(["-s", "spider"])
            self.assertEqual(0, code)
            labels = picker.call_args.kwargs["labels"]
            self.assertIn("[SourceC] Spider-Man: Brand New Day (2026)", labels)
            self.assertEqual(len(labels), 20)
            self.assertIn("SourceC 20", out.getvalue())

    def test_truncation_reports_shown_count_when_cap_applies(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            ext_root = root / "exts"
            results = [(f"Spider-Man {i}", f"https://example.invalid/{i}") for i in range(20)]
            write_provider_extension(ext_root, name="SourceC", results=results)
            cfg = root / "config.json"
            cfg.write_text(json.dumps({
                "schema_version": 2,
                "extensions_dir": str(ext_root),
                "search": {"per_source": 15, "max_results": 200},
            }), encoding="utf-8")
            with patch("eiga_cli.config._default_config_path", return_value=cfg), \
                 patch("eiga_cli.config._default_cache_dir", return_value=root / "cache"), \
                 patch("eiga_cli.app.Media") as media_cls, \
                 redirect_stdout(io.StringIO()) as out:
                media_cls.return_value.process.return_value = True
                code = main(["-s", "spider"])
            self.assertEqual(0, code)
            rendered = out.getvalue()
            self.assertIn("SourceC 20 (15 shown)", rendered)
            self.assertIn("search.per_source", rendered)


if __name__ == "__main__":
    unittest.main()
