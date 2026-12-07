# Task: TUI Design System and Message Styles
- **Status:** TODO
- **Created:** 2026-12-06

## Objective
Create a small, centralized TUI styling layer for eiga-cli (theme palette, semantic message helpers, shared Rich console) so all user-facing output is consistent and easy to extend.

## Context
- Current output is ad-hoc: `Console()` is instantiated separately in `app.py`, `media.py`, `player.py`, and `api/crawl.py`; `self_cmd.py` and `extensions/manager.py` use plain `print()`.
- Messages use inline tags (`[red]`, `[yellow]`, `[green]`, `[dim]`) with no shared semantics.
- Prompts (`api/prompts.py`) use InquirerPy defaults with no custom style.
- The goal is a polished TUI feel (colors, clear message types, consistent formatting) while keeping the CLI lightweight and terminal-safe.

## Steps / Checklist
- [ ] Audit all user-facing output paths (`app.py`, `media.py`, `player.py`, `api/crawl.py`, `self_cmd.py`, `extensions/manager.py`, `api/prompts.py`) and categorize message types (info, success, warning, error, action, muted/debug, selection/header).
- [ ] Add a shared UI module (e.g. `eiga_cli/ui/` or `eiga_cli/ui.py`) with a single console factory, theme/palette constants, and helpers like `info/success/warn/error/detail`.
- [ ] Define a Rich `Theme` (and optional InquirerPy style mapping) with distinct colors for each message type; ensure readable defaults on dark/light terminals and no-color fallback behavior.
- [ ] Replace scattered `Console()`/inline color usage with the shared helpers; keep message meaning unchanged.
- [ ] Standardize status labels/formatting for extension states (`ok/broken/incompatible/needs update`) and command feedback.
- [ ] Add/adjust tests for any pure formatting helpers (no snapshot-heavy tests; keep deterministic).
- [ ] Run `python3 -m unittest` and `python3 scripts/verify.py --skip-bundle`.

## Notes / Design Decisions
- Keep the surface small and dependency-free beyond existing `rich`/`InquirerPy`.
- Do not hardcode site/provider branding; this is core runtime UI.
- Prefer semantic helpers over raw markup sprinkled across modules.
