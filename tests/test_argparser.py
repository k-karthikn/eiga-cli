import io
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest.mock import patch

from src.argparser import ArgParse
from src.version import EMBEDDED_PLAYER_VERSION


class ArgParseTests(unittest.TestCase):
    def parse(self, *argv: str) -> ArgParse:
        with patch("sys.argv", ["eiga-cli", *argv]):
            return ArgParse().parse()

    def assertRejected(self, *argv: str) -> None:
        with patch("sys.argv", ["eiga-cli", *argv]), redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit):
                ArgParse().parse()

    def test_redacted-source_search(self):
        args = self.parse("--localized", "-s", "leo", "-y", "2023")
        self.assertEqual("leo", args.query)
        self.assertEqual("2023", args.year)
        self.assertFalse(args.localized)
        self.assertFalse(args.english)
        self.assertFalse(args.latest)
        self.assertFalse(args.redacted-source)
        self.assertTrue(args.download)

    def test_english_search_and_play(self):
        args = self.parse("--english", "-s", "Avatar", "-y", "2009", "--play")
        self.assertEqual("Avatar", args.query)
        self.assertEqual("2009", args.year)
        self.assertTrue(args.english)
        self.assertFalse(args.localized)
        self.assertFalse(args.localized)
        self.assertFalse(args.download)

    def test_dubbed_search_and_play(self):
        args = self.parse("--localized", "--localized", "--search", "Spider", "Man", "--play")
        self.assertEqual("Spider Man", args.query)
        self.assertTrue(args.localized)
        self.assertFalse(args.download)

    def test_latest_listing(self):
        latest = self.parse("--localized", "--latest")
        self.assertTrue(latest.latest)
        self.assertIsNone(latest.query)
        self.assertFalse(latest.localized)

    def test_yts_search(self):
        args = self.parse("--redacted-source", "-s", "spider", "man", "2026", "-y", "2026")
        self.assertEqual("spider man 2026", args.query)
        self.assertEqual("2026", args.year)
        self.assertTrue(args.redacted-source)
        self.assertFalse(args.localized)
        self.assertFalse(args.english)
        self.assertFalse(args.latest)
        self.assertTrue(args.download)

    def test_yts_requires_search_and_rejects_conflicting_flags(self):
        self.assertRejected("--redacted-source")
        self.assertRejected("--redacted-source", "--latest")
        self.assertRejected("--redacted-source", "-y", "2026")
        self.assertRejected("--redacted-source", "--localized", "-s", "jjk")
        self.assertRejected("--redacted-source", "--english", "-s", "jjk")
        self.assertRejected("--redacted-source", "--localized", "-s", "jjk")

    def test_legacy_commands_and_missing_provider_are_rejected(self):
        self.assertRejected("list-latest")
        self.assertRejected("list-localized")
        self.assertRejected("-s", "leo")
        self.assertRejected("--localized", "-s", "leo")

    def test_unsupported_and_conflicting_flags_are_rejected(self):
        self.assertRejected("--localized", "--localized", "--latest")
        self.assertRejected("--localized", "--latest", "-s", "leo")
        self.assertRejected("--localized", "--latest", "-y", "2023")
        self.assertRejected("--localized", "-y", "2023")
        self.assertRejected("--localized")
        self.assertRejected("--localized", "--localized")
        self.assertRejected("--localized", "-p", "-d")

    def test_player_version_prints_embedded_version_without_network(self):
        output = io.StringIO()
        with patch("sys.argv", ["eiga-cli", "--player-version"]), redirect_stdout(output):
            with self.assertRaises(SystemExit) as exit:
                ArgParse().parse()
        self.assertEqual(0, exit.exception.code)
        self.assertIn(f"eiga-player {EMBEDDED_PLAYER_VERSION}", output.getvalue())

    def test_english_requires_search_and_rejects_conflicting_flags(self):
        self.assertRejected("--english")
        self.assertRejected("--english", "--latest")
        self.assertRejected("--english", "-y", "2009")
        self.assertRejected("--english", "--localized", "-s", "avatar")
        self.assertRejected("--english", "--localized", "-s", "avatar")


if __name__ == "__main__":
    unittest.main()
