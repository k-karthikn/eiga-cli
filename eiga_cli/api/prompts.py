from __future__ import annotations

import argparse
import sys
from typing import Any, Sequence

from InquirerPy import inquirer
from InquirerPy.base import Choice

from .errors import SelectionCancelled
from .types import Link, SearchResult


def add_search_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("-s", "--search", nargs="+", metavar="QUERY", help="Search query")
    parser.add_argument("-y", "--year", metavar="YEAR", help="Optional year filter")


def _no_match_message() -> str:
    return "No matches — clear the filter, or press Ctrl-C to cancel."


async def choose_link(message: str, links: Sequence[Link],
                      labels: Sequence[str] | None = None) -> Link:
    """Keep Link objects out of InquirerPy's recursive Choice conversion."""
    names = list(labels) if labels is not None else [link.title for link in links]
    choices = [Choice(value=index, name=name) for index, name in enumerate(names)]
    while True:
        try:
            selected = await inquirer.fuzzy(message=message, choices=choices).execute_async()
        except (KeyboardInterrupt, EOFError) as exc:
            raise SelectionCancelled("Selection cancelled.") from exc
        if isinstance(selected, int) and 0 <= selected < len(links):
            return links[selected]
        if selected is None and links:
            print(_no_match_message(), file=sys.stderr)
            continue
        raise SelectionCancelled("Selection cancelled.")


async def choose_search_result(message: str, results: Sequence[SearchResult],
                               labels: Sequence[str] | None = None) -> SearchResult:
    """Fuzzy picker variant for explore results (keeps SearchResult objects)."""
    names = list(labels) if labels is not None else [result.title for result in results]
    choices = [Choice(value=index, name=name) for index, name in enumerate(names)]
    while True:
        try:
            selected = await inquirer.fuzzy(message=message, choices=choices).execute_async()
        except (KeyboardInterrupt, EOFError) as exc:
            raise SelectionCancelled("Selection cancelled.") from exc
        if isinstance(selected, int) and 0 <= selected < len(results):
            return results[selected]
        if selected is None and results:
            print(_no_match_message(), file=sys.stderr)
            continue
        raise SelectionCancelled("Selection cancelled.")


async def select(message: str, choices: Sequence[Choice], default: Any = None) -> Any:
    try:
        return await inquirer.select(message=message, choices=list(choices),
                                     default=default).execute_async()
    except (KeyboardInterrupt, EOFError) as exc:
        raise SelectionCancelled("Selection cancelled.") from exc


async def confirm(message: str, default: bool = False) -> bool:
    try:
        return bool(await inquirer.confirm(message=message, default=default).execute_async())
    except (KeyboardInterrupt, EOFError) as exc:
        raise SelectionCancelled("Selection cancelled.") from exc


async def text(message: str, default: str = "") -> str:
    try:
        return str(await inquirer.text(message=message, default=default).execute_async())
    except (KeyboardInterrupt, EOFError) as exc:
        raise SelectionCancelled("Selection cancelled.") from exc


class Prompts:
    choose_link = staticmethod(choose_link)
    choose_search_result = staticmethod(choose_search_result)
    select = staticmethod(select)
    confirm = staticmethod(confirm)
    text = staticmethod(text)
