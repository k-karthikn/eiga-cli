import asyncio
import time
import unittest

from eiga_cli.api import SearchResult
from eiga_cli.explore import (SearchTask, TaskOutcome, coverage, fan_out,
                              merge, merge_with_stats)


def result(title, url, source="A", **kwargs):
    return SearchResult(title=title, url=url, source=source, **kwargs)


def task(source, results=None, exc=None, delay=0.0):
    async def run():
        if delay:
            await asyncio.sleep(delay)
        if exc is not None:
            raise exc
        return list(results or [])
    return SearchTask(source=source, run=run)


class FanOutTests(unittest.TestCase):
    def test_all_ok_preserves_task_order(self):
        outcomes = asyncio.run(fan_out([
            task("A", [result("A1", "https://a.example/1")]),
            task("B", [result("B1", "https://b.example/1")]),
        ]))
        self.assertEqual([o.source for o in outcomes], ["A", "B"])
        self.assertEqual([len(o.results) for o in outcomes], [1, 1])
        self.assertTrue(all(o.status == "ok" for o in outcomes))

    def test_partial_error_keeps_other_sources(self):
        outcomes = asyncio.run(fan_out([
            task("A", [result("A1", "https://a.example/1")]),
            task("B", exc=RuntimeError("boom")),
            task("C", [result("C1", "https://c.example/1")]),
        ]))
        self.assertEqual(outcomes[1].status, "error")
        self.assertEqual(outcomes[1].error, "boom")
        self.assertEqual(outcomes[0].results[0].title, "A1")
        self.assertEqual(outcomes[2].results[0].title, "C1")

    def test_timeout_does_not_block_others(self):
        started = time.monotonic()
        outcomes = asyncio.run(fan_out([
            task("slow", [result("late", "https://slow.example/1")], delay=5),
            task("fast", [result("early", "https://fast.example/1")]),
        ], timeout=0.05))
        elapsed = time.monotonic() - started
        self.assertLess(elapsed, 2.0)
        self.assertTrue(outcomes[0].timed_out)
        self.assertEqual(outcomes[0].status, "timeout")
        self.assertEqual(outcomes[1].status, "ok")

    def test_empty_results_and_no_tasks(self):
        outcomes = asyncio.run(fan_out([task("A", [])]))
        self.assertEqual(outcomes[0].results, [])
        self.assertEqual(outcomes[0].status, "ok")
        self.assertEqual(asyncio.run(fan_out([])), [])

    def test_coverage_reports_status_and_counts(self):
        outcomes = [
            TaskOutcome("A", [result("x", "https://a.example/1")]),
            TaskOutcome("B", [], error="timed out", timed_out=True),
            TaskOutcome("C", [], error="bad"),
        ]
        self.assertEqual(coverage(outcomes), [
            ("A", 1, "ok"), ("B", 0, "timeout"), ("C", 0, "error"),
        ])


class MergeTests(unittest.TestCase):
    def test_dedupes_by_url_across_sources(self):
        outcomes = [
            TaskOutcome("A", [result("One", "https://x.example/a", "A")]),
            TaskOutcome("B", [result("One again", "https://x.example/a", "B")]),
        ]
        merged = merge(outcomes)
        self.assertEqual(len(merged), 1)
        self.assertEqual(merged[0].source, "A")

    def test_per_source_cap(self):
        outcomes = [
            TaskOutcome("A", [result(f"A{i}", f"https://a.example/{i}") for i in range(5)]),
            TaskOutcome("B", [result(f"B{i}", f"https://b.example/{i}", "B") for i in range(5)]),
        ]
        merged = merge(outcomes, per_source=2)
        self.assertEqual(len(merged), 4)
        self.assertEqual([r.source for r in merged], ["A", "A", "B", "B"])

    def test_default_cap_keeps_index_19_result(self):
        results = [result(f"Spider-Man {i}", f"https://y.example/{i}", "redacted-source") for i in range(19)]
        results.append(result("Spider-Man: Brand New Day (2026)", "https://y.example/2026",
                              "redacted-source", year="2026"))
        outcomes = [
            TaskOutcome("redacted-source", [result("Spider-Man (2002)", "https://i.example/1", "redacted-source"),
                                    result("Spider-Man 2 (2004)", "https://i.example/2", "redacted-source"),
                                    result("Spider-Man 3 (2007)", "https://i.example/3", "redacted-source")]),
            TaskOutcome("redacted-source", results),
        ]

        merged = merge(outcomes)

        self.assertTrue(any(item.year == "2026" for item in merged))
        self.assertIn("Spider-Man: Brand New Day (2026)", [item.title for item in merged])

    def test_zero_per_source_means_unlimited(self):
        outcomes = [
            TaskOutcome("redacted-source", [result(f"Movie {i}", f"https://y.example/{i}", "redacted-source")
                                for i in range(30)]),
        ]
        merged = merge(outcomes, per_source=0)
        self.assertEqual(len(merged), 30)

    def test_none_per_source_means_unlimited(self):
        outcomes = [
            TaskOutcome("redacted-source", [result(f"Movie {i}", f"https://y.example/{i}", "redacted-source")
                                for i in range(30)]),
        ]
        merged = merge(outcomes, per_source=None, max_results=None)
        self.assertEqual(len(merged), 30)

    def test_max_results_caps_total_but_reports_truncation(self):
        outcomes = [
            TaskOutcome("A", [result(f"A{i}", f"https://a.example/{i}", "A") for i in range(5)]),
            TaskOutcome("B", [result(f"B{i}", f"https://b.example/{i}", "B") for i in range(5)]),
        ]
        merged, stats = merge_with_stats(outcomes, per_source=None, max_results=6)
        self.assertEqual(len(merged), 6)
        self.assertEqual(stats.provider["A"], 5)
        self.assertEqual(stats.provider["B"], 5)
        self.assertEqual(stats.shown["A"] + stats.shown["B"], 6)
        self.assertEqual(stats.dropped["A"] + stats.dropped["B"], 4)
        self.assertTrue(any(stats.truncated(source) for source in ("A", "B")))

    def test_merge_stats_reports_per_source_truncation_without_hiding_count(self):
        outcomes = [TaskOutcome("redacted-source", [result(f"Movie {i}", f"https://y.example/{i}", "redacted-source")
                                        for i in range(26)])]
        merged, stats = merge_with_stats(outcomes, per_source=15, max_results=None)
        self.assertEqual(len(merged), 15)
        self.assertEqual(stats.provider["redacted-source"], 26)
        self.assertEqual(stats.shown["redacted-source"], 15)
        self.assertEqual(stats.dropped["redacted-source"], 11)
        self.assertEqual(stats.shown_label("redacted-source", 26), "26 (15 shown)")

    def test_drops_failed_sources(self):
        outcomes = [
            TaskOutcome("A", [result("A1", "https://a.example/1")]),
            TaskOutcome("B", [], error="boom"),
            TaskOutcome("C", [], error="timed out", timed_out=True),
            TaskOutcome("D", [result("D1", "https://d.example/1")]),
        ]
        merged = merge(outcomes)
        self.assertEqual([r.title for r in merged], ["A1", "D1"])

    def test_rank_exact_then_prefix_then_year_then_source_order(self):
        outcomes = [
            TaskOutcome("A", [result("Something Else", "https://a.example/1", "A")]),
            TaskOutcome("B", [result("Spider", "https://b.example/1", "B")]),
            TaskOutcome("C", [result("Spider Man", "https://c.example/1", "C")]),
            TaskOutcome("D", [result("Spider Man 2002", "https://d.example/1", "D", year="2002")]),
        ]
        merged = merge(outcomes, query="spider", year="2002")
        self.assertEqual([r.title for r in merged],
                         ["Spider", "Spider Man 2002", "Spider Man", "Something Else"])

    def test_year_match_breaks_prefix_tie(self):
        outcomes = [
            TaskOutcome("A", [result("Spider Man", "https://a.example/1", "A", year="1999")]),
            TaskOutcome("B", [result("Spider Man", "https://b.example/1", "B", year="2002")]),
        ]
        merged = merge(outcomes, query="spider", year="2002")
        self.assertEqual(merged[0].url, "https://b.example/1")

    def test_score_is_a_deterministic_tiebreaker(self):
        outcomes = [
            TaskOutcome("A", [result("Same", "https://a.example/1", "A", score=0.1)]),
            TaskOutcome("B", [result("Same", "https://b.example/1", "B", score=0.9)]),
        ]
        merged = merge(outcomes)
        self.assertEqual(merged[0].url, "https://b.example/1")

    def test_preserves_metadata_fields(self):
        outcomes = [TaskOutcome("A", [result("Film", "https://a.example/1", "A",
                                             year="2020", kind="media", referer="https://a.example/")])]
        merged = merge(outcomes)
        self.assertEqual(merged[0].year, "2020")
        self.assertEqual(merged[0].kind, "media")
        self.assertEqual(merged[0].referer, "https://a.example/")

    def test_deterministic_for_same_input(self):
        outcomes = [
            TaskOutcome("A", [result("A", "https://a.example/1")]),
            TaskOutcome("B", [result("B", "https://b.example/1")]),
        ]
        self.assertEqual(merge(outcomes), merge(outcomes))


if __name__ == "__main__":
    unittest.main()
