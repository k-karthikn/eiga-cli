import asyncio
import unittest
from unittest.mock import AsyncMock, MagicMock, patch

from eiga_cli.api import Link, SearchResult, SelectionCancelled, choose_link, choose_search_result


class PromptTests(unittest.TestCase):
    def test_choose_search_result_reprompts_on_zero_match_none(self):
        results = [SearchResult("A", "https://a.example", "S"), SearchResult("B", "https://b.example", "S")]
        prompt = AsyncMock()
        prompt.execute_async.side_effect = [None, 1]
        fake = MagicMock(return_value=prompt)
        with patch("eiga_cli.api.prompts.inquirer.fuzzy", fake):
            chosen = asyncio.run(choose_search_result("Pick:", results))
        self.assertEqual(chosen.title, "B")
        self.assertEqual(fake.call_count, 2)

    def test_choose_link_ctrl_c_cancels_cleanly(self):
        links = [Link("A", "https://a.example")]
        prompt = AsyncMock()
        prompt.execute_async.side_effect = KeyboardInterrupt()
        fake = MagicMock(return_value=prompt)
        with patch("eiga_cli.api.prompts.inquirer.fuzzy", fake):
            with self.assertRaises(SelectionCancelled) as ctx:
                asyncio.run(choose_link("Pick:", links))
        self.assertEqual(str(ctx.exception), "Selection cancelled.")

    def test_choose_link_reprompts_then_ctrl_c(self):
        links = [Link("A", "https://a.example")]
        prompt = AsyncMock()
        prompt.execute_async.side_effect = [None, KeyboardInterrupt()]
        fake = MagicMock(return_value=prompt)
        with patch("eiga_cli.api.prompts.inquirer.fuzzy", fake), patch("builtins.print") as printed:
            with self.assertRaises(SelectionCancelled):
                asyncio.run(choose_link("Pick:", links))
        self.assertTrue(any("No matches" in str(call) for call in printed.call_args_list))


if __name__ == "__main__":
    unittest.main()
