"""Shared terminal UI helpers for consistent, semantic output.

Keep this module lightweight and dependency-light (Rich/InquirerPy already used by CLI).
Avoid provider/site branding.
"""

from __future__ import annotations

from contextlib import contextmanager
from typing import Any, Iterator

from rich.console import Console
from rich.theme import Theme

UI_THEME = Theme(
    {
        "info": "cyan",
        "success": "green",
        "warning": "yellow",
        "error": "bold red",
        "action": "cyan",
        "muted": "dim",
        "header": "bold",
        "label": "bold cyan",
        "status.ok": "green",
        "status.bad": "red",
        "status.warn": "yellow",
    }
)

console = Console(theme=UI_THEME)

# InquirerPy style (optional; imported lazily by prompts).
PROMPT_STYLE = {
    "questionmark": "#00bcd4 bold",
    "question": "bold",
    "answer": "#4caf50",
    "pointer": "#00bcd4 bold",
    "highlighted": "#00bcd4 bold",
    "selected": "#4caf50",
    "separator": "#6c6c6c",
    "instruction": "#858585",
    "input": "",
}


def info(message: Any, *, markup: bool = True, **kwargs: Any) -> None:
    console.print(message, style="info", markup=markup, **kwargs)


def success(message: Any, *, markup: bool = True, **kwargs: Any) -> None:
    console.print(message, style="success", markup=markup, **kwargs)


def warn(message: Any, *, markup: bool = True, **kwargs: Any) -> None:
    console.print(message, style="warning", markup=markup, **kwargs)


def error(message: Any, *, markup: bool = True, **kwargs: Any) -> None:
    console.print(message, style="error", markup=markup, **kwargs)


def detail(message: Any, *, markup: bool = True, **kwargs: Any) -> None:
    console.print(message, style="muted", markup=markup, **kwargs)


def header(message: Any, *, markup: bool = True, **kwargs: Any) -> None:
    console.print(message, style="header", markup=markup, **kwargs)


def print_kv(key: str, value: Any, *, key_style: str = "muted", value_style: str = "") -> None:
    """Print a simple key: value line with consistent styling."""
    console.print(f"{key}: ", style=key_style, end="")
    console.print(str(value), style=value_style, markup=False)


def status_style(status_name: str) -> str:
    normalized = (status_name or "").lower()
    if normalized == "ok":
        return "status.ok"
    if normalized in {"broken", "incompatible", "error", "modified", "invalid", "missing"}:
        return "status.bad"
    if normalized in {"needs update", "needs_update", "warning"}:
        return "status.warn"
    return "muted"


def format_status(status_name: str) -> str:
    """Human label for extension/install status values."""
    normalized = (status_name or "").strip().lower().replace("_", " ")
    labels = {
        "ok": "ok",
        "broken": "broken",
        "incompatible": "incompatible",
        "needs update": "needs update",
    }
    return labels.get(normalized, normalized or "unknown")


@contextmanager
def status(message: str, *, spinner: str = "dots", enabled: bool | None = None) -> Iterator[None]:
    """Show a spinner/status for a sync block.

    Disabled automatically on non-interactive terminals to keep piped/CI output clean.
    Stops before prompts by caller control.
    """
    show = console.is_terminal if enabled is None else enabled
    if not show:
        yield
        return
    with console.status(f"[action]{message}[/action]", spinner=spinner):
        yield


__all__ = [
    "UI_THEME",
    "PROMPT_STYLE",
    "console",
    "info",
    "success",
    "warn",
    "error",
    "detail",
    "header",
    "print_kv",
    "status_style",
    "format_status",
    "status",
]
