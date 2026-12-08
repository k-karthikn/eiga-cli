# Task: Navigation and Prompt UX Improvements
- **Status:** DONE
- **Created:** 2026-12-06

## Objective
Make interactive flows feel polished and navigable by adding consistent prompt styling, clear cancel/back behavior, and a "go previous" option where it is safe.

## Context
- Interactive selection is handled by `eiga_cli/api/prompts.py` (InquirerPy `fuzzy`/`select`/`confirm`/`text`) and used by core/extension flows.
- `eiga_cli/media.py` uses a plain `console.input("Choose 1–4: ")` for download method selection, which is inconsistent with the rest of the TUI.
- `resolve_chain()` (`eiga_cli/api/resolve.py`) prompts for release/quality/server choices but offers no way to go back to the previous choice; a wrong pick forces cancel/restart.
- Any navigation change must preserve the public extension API (`eiga_cli.api.prompts` / `choose_link`) or be introduced compatibly.

## Steps / Checklist
- [ ] Map all interactive entry points (search/choice selection, resolve-chain choices, download action prompt, confirm/text prompts) and define expected cancel/back behavior.
- [ ] Replace the manual download-method prompt in `media.py` with a styled InquirerPy select (keep options: yt-dlp, ffmpeg, Browser, Print URL).
- [ ] Add a reusable "Back"/"Cancel" choice pattern for prompt helpers (label/color consistent with the theme from task 026).
- [ ] Implement go-previous navigation in `resolve_chain()` by tracking visited choice history; allow returning to the prior selection step without breaking loop/visited protections.
- [ ] Ensure Ctrl+C/EOF still maps to `SelectionCancelled` with clean messaging (no traceback).
- [ ] Keep `choose_link`/`select`/`confirm`/`text` API compatible for extensions; if adding optional args, default them safely.
- [ ] Add unit tests for prompt wrapper behavior and resolve-chain back-navigation (mock prompts/fetches; no network).
- [ ] Run `python3 -m unittest` and `python3 scripts/verify.py --skip-bundle`.

## Notes / Design Decisions
- "Back" should be explicit and only shown when there is a previous step (avoid confusing top-level menus).
- Do not make extensions responsible for navigation; core should own it.
- Preserve non-interactive flows (`--print-url`, direct media links, extension commands with args).

## Verification (2026-12-08)
- Replaced manual download-method prompt in `eiga_cli/media.py` with styled InquirerPy select (non-interactive fallback preserved).
- Added optional `allow_back` navigation support to `api/prompts.choose_link` (default False; API-compatible for extensions).
- Implemented go-previous navigation in `api/resolve.py` (`resolve_chain`) with explicit Back option and history restore.
- Ctrl+C/EOF continue to map to `SelectionCancelled`.
- Added tests: `tests/test_resolve_nav.py`; existing prompt tests pass.
- Verified: `./.venv/bin/python -m unittest discover -s tests` (189 OK), `./.venv/bin/python scripts/verify.py --skip-bundle`.
