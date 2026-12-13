import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from eiga_cli.app import main
from eiga_cli.cli import _extract_globals
from support import write_demo_extension


class GlobalParsingTests(unittest.TestCase):
    def test_self_update_version_flag_is_not_global(self):
        globals_, rest = _extract_globals(["self", "update", "--version", "0.8.2"])
        self.assertFalse(globals_.show_version)
        self.assertEqual(rest, ["self", "update", "--version", "0.8.2"])

    def test_self_update_tag_flag_is_not_global(self):
        globals_, rest = _extract_globals(["self", "check-update", "--tag", "v0.8.2"])
        self.assertFalse(globals_.show_version)
        self.assertEqual(rest, ["self", "check-update", "--tag", "v0.8.2"])

    def test_global_version_flag_still_works(self):
        globals_, rest = _extract_globals(["--version"])
        self.assertTrue(globals_.show_version)
        self.assertEqual(rest, [])

    def test_global_flags_before_self_are_still_extracted(self):
        globals_, rest = _extract_globals(["--log-level", "debug", "self", "info"])
        self.assertEqual(globals_.log_level, "debug")
        self.assertEqual(rest, ["self", "info"])

    def test_self_dispatch_forwards_version_flag(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            cfg = root / "config.json"
            cfg.write_text(json.dumps({"schema_version": 2, "extensions_dir": str(root / "missing")}), encoding="utf-8")
            with patch("eiga_cli.config._default_config_path", return_value=cfg), \
                 patch("eiga_cli.config._default_cache_dir", return_value=root / "cache"), \
                 patch("eiga_cli.self_cmd.cli_main", return_value=0) as self_cli:
                code = main(["self", "update", "--version", "0.8.2"])
        self.assertEqual(0, code)
        self_cli.assert_called_once_with(["update", "--version", "0.8.2"])

    def test_player_selection_flags_are_extracted_from_command_args(self):
        for argv, expected in (
            (["--player", "mpv", "demo", "-s", "x"], "mpv"),
            (["--player=browser", "demo", "-s", "x"], "browser"),
            (["--vlc", "demo"], "vlc"),
            (["--mpv", "demo"], "mpv"),
        ):
            with self.subTest(argv=argv):
                globals_, rest = _extract_globals(argv)
                self.assertEqual(expected, globals_.player)
                self.assertEqual("demo", rest[0])

    def test_player_menu_flags_are_extracted(self):
        globals_, rest = _extract_globals(["--ask", "demo"])
        self.assertIs(True, globals_.ask)
        self.assertEqual(["demo"], rest)
        globals_, rest = _extract_globals(["--no-ask", "demo"])
        self.assertIs(False, globals_.ask)
        self.assertEqual(["demo"], rest)

    def test_conflicting_player_flags_are_rejected(self):
        for argv in (["--player", "mpv", "--vlc"], ["--vlc", "--mpv"],
                     ["--player", "auto", "--player", "mpv"],
                     ["--ask", "--no-ask"]):
            with self.subTest(argv=argv), self.assertRaises(SystemExit):
                _extract_globals(argv)

    def test_player_flags_require_values(self):
        for argv in (["--player"], ["--default-player"], ["--player="]):
            with self.subTest(argv=argv), self.assertRaises(SystemExit):
                _extract_globals(argv)

    def test_saved_default_and_config_actions_are_extracted(self):
        globals_, rest = _extract_globals(["--default-player", "mpv"])
        self.assertEqual("mpv", globals_.default_player)
        self.assertEqual([], rest)
        globals_, rest = _extract_globals(["--default-player=none", "--player-config"])
        self.assertEqual("none", globals_.default_player)
        self.assertTrue(globals_.show_player_config)
        self.assertEqual([], rest)


class CliRuntimeTests(unittest.TestCase):
    def test_help_works_with_no_extensions(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            cfg = root / "config.json"
            cfg.write_text(json.dumps({"schema_version": 2, "extensions_dir": str(root / "missing")}), encoding="utf-8")
            out = io.StringIO()
            with patch("eiga_cli.config._default_config_path", return_value=cfg), \
                 patch("eiga_cli.config._default_cache_dir", return_value=root / "cache"), \
                 redirect_stdout(out):
                code = main(["--help"])
            self.assertEqual(0, code)
            text = out.getvalue()
            self.assertIn("eiga-cli", text)
            self.assertIn("--list-extensions", text)

    def test_list_extensions_loads_fixture(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            ext_root = root / "exts"
            write_demo_extension(ext_root)
            cfg = root / "config.json"
            cfg.write_text(json.dumps({"schema_version": 2, "extensions_dir": str(ext_root)}), encoding="utf-8")
            out = io.StringIO()
            with patch("eiga_cli.config._default_config_path", return_value=cfg), \
                 patch("eiga_cli.config._default_cache_dir", return_value=root / "cache"), \
                 redirect_stdout(out):
                code = main(["--list-extensions"])
            self.assertEqual(0, code)
            self.assertIn("demo", out.getvalue())

    def test_command_dispatch_calls_media_process(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            ext_root = root / "exts"
            write_demo_extension(ext_root, referer="https://example.invalid/")
            cfg = root / "config.json"
            cfg.write_text(json.dumps({"schema_version": 2, "extensions_dir": str(ext_root)}), encoding="utf-8")
            with patch("eiga_cli.config._default_config_path", return_value=cfg), \
                 patch("eiga_cli.config._default_cache_dir", return_value=root / "cache"), \
                 patch("eiga_cli.app.Media") as media_cls:
                media_cls.return_value.process.return_value = True
                media_cls._safe_name.side_effect = lambda v: v
                media_cls._available_path.side_effect = lambda p: p
                code = main(["demo", "-s", "hello"])
            self.assertEqual(0, code)
            media_cls.assert_called_once()
            media_cls.return_value.process.assert_called_once_with(True)

    def test_player_config_actions_are_forwarded_to_the_player(self):
        for argv, expected in (
            (["--default-player", "mpv"], ["--default-player", "mpv"]),
            (["--default-player=none"], ["--default-player", "none"]),
            (["--player-config"], ["--show-config"]),
        ):
            with self.subTest(argv=argv), tempfile.TemporaryDirectory() as d:
                root = Path(d)
                cfg = root / "config.json"
                cfg.write_text(json.dumps({"schema_version": 2, "extensions_dir": str(root / "missing")}), encoding="utf-8")
                with patch("eiga_cli.config._default_config_path", return_value=cfg), \
                     patch("eiga_cli.config._default_cache_dir", return_value=root / "cache"), \
                     patch("eiga_cli.app.player_main", return_value=0) as player:
                    code = main(argv)
                self.assertEqual(0, code)
                player.assert_called_once_with(expected)

    def test_player_config_action_reports_missing_player_runtime(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            cfg = root / "config.json"
            cfg.write_text(json.dumps({"schema_version": 2, "extensions_dir": str(root / "missing")}), encoding="utf-8")
            with patch("eiga_cli.config._default_config_path", return_value=cfg), \
                 patch("eiga_cli.config._default_cache_dir", return_value=root / "cache"), \
                 patch("eiga_cli.app.player_main", side_effect=RuntimeError("player not installed")), \
                 redirect_stdout(io.StringIO()):
                code = main(["--player-config"])
        self.assertEqual(1, code)

    def test_help_with_player_flag_does_not_treat_its_value_as_a_command(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            cfg = root / "config.json"
            cfg.write_text(json.dumps({"schema_version": 2, "extensions_dir": str(root / "missing")}), encoding="utf-8")
            out = io.StringIO()
            with patch("eiga_cli.config._default_config_path", return_value=cfg), \
                 patch("eiga_cli.config._default_cache_dir", return_value=root / "cache"), \
                 redirect_stdout(out):
                code = main(["--player", "mpv", "--help"])
            self.assertEqual(0, code)
            self.assertIn("--player NAME", out.getvalue())

    def test_print_url_prints_resolved_url_and_skips_action(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            ext_root = root / "exts"
            write_demo_extension(ext_root, referer="https://example.invalid/")
            cfg = root / "config.json"
            cfg.write_text(json.dumps({"schema_version": 2, "extensions_dir": str(ext_root)}), encoding="utf-8")
            out = io.StringIO()
            with patch("eiga_cli.config._default_config_path", return_value=cfg), \
                 patch("eiga_cli.config._default_cache_dir", return_value=root / "cache"), \
                 patch("eiga_cli.app.Media") as media_cls, \
                 redirect_stdout(out):
                media_cls.return_value.process.return_value = True
                media_cls.return_value.url = "https://example.invalid/video.mp4"
                media_cls._safe_name.side_effect = lambda v: v
                media_cls._available_path.side_effect = lambda p: p
                code = main(["--print-url", "demo", "-s", "hello"])
            self.assertEqual(0, code)
            media_cls.return_value.process.assert_not_called()
            self.assertIn("https://example.invalid/video.mp4", out.getvalue())

if __name__ == "__main__":
    unittest.main()
