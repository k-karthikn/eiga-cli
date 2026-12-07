# Task: Polish Output Surfaces and Media Action Flow
- **Status:** TODO
- **Created:** 2026-12-06

## Objective
Polish the remaining user-facing surfaces (extensions list/info, self commands, final media action messages) so the CLI feels cohesive, readable, and high quality.

## Context
- `--list-extensions` / `--extension-info` currently print plain aligned text; status/errors are not visually prioritized.
- `extensions` and `self` subcommands mostly use plain `print()` and lack the same styling as runtime commands.
- `app.py` shows the resolved URL and then hands off to media; `media.py` mixes prompts, action messages, and URL fallback output.
- The project needs to feel "highly polished" without becoming noisy or breaking scriptability.

## Steps / Checklist
- [ ] Redesign extension list/info output using Rich tables/panels (or clean formatted text) with clear status colors and command metadata.
- [ ] Style `eiga-cli extensions` subcommand output (install/update/remove/list) consistently; keep JSON output modes machine-clean where applicable.
- [ ] Style `eiga-cli self` human output (info/check-update/update) consistently; keep `--json` output unchanged.
- [ ] Improve final action presentation: resolved media summary (title/source/kind) and next action (play/download/open magnet/print URL) with distinct message colors.
- [ ] Make error/cancel/interrupt messages consistent across `app.py`, media/player flows, and extension manager.
- [ ] Verify help/empty-state messages are friendly and actionable (no extensions found, missing tool, no torrent handler, unknown command).
- [ ] Add/update tests for CLI output contracts that are intentionally stable (JSON and key lines only).
- [ ] Run `python3 -m unittest` and `python3 scripts/verify.py --skip-bundle`.

## Notes / Design Decisions
- Preserve script-friendly behavior: `--print-url` prints URL; `--json` stays JSON-only.
- Avoid heavy ASCII art/banner noise; polish should come from spacing, color semantics, and clarity.
- Keep core source-neutral; no provider-specific branding in core UI.
