# Task: Loading Animations and Progress Feedback
- **Status:** DONE
- **Created:** 2026-12-06

## Objective
Add clear, non-noisy loading/progress feedback for slow operations (catalogue fetch/crawl, resolve chain, download handoff) so the TUI feels responsive and polished.

## Context
- Catalogue crawling (`api/crawl.py`) and page fetching (`api/fetch.py`) can take time but currently provide no spinner/status; users only see warnings at the end.
- `resolve_chain()` may step through multiple pages/choices with no "working" indicator between selections.
- Downloads call `yt-dlp`/`ffmpeg` as subprocesses and print only start/end messages; playback handoff prints only on failure.
- Rich is already a dependency and provides `Status`/spinner/progress primitives.

## Steps / Checklist
- [ ] Identify slow user-visible operations and define where status should appear (catalogue load, search crawl, resolving link, opening player, starting download).
- [ ] Add a small status/spinner helper in the shared UI layer (from task 026) that is safe with prompts (spinner stops before InquirerPy input).
- [ ] Show a spinner/status while collecting catalogue pages and while resolving the selected link chain; include concise context (e.g. "Resolving media link...").
- [ ] Keep warning/error messages informative (existing "reached N pages / incomplete results" cases) and style them via semantic helpers.
- [ ] Add lightweight feedback for download startup and completion/failure; do not parse yt-dlp/ffmpeg output unless it can be done robustly.
- [ ] Ensure `--print-url` and non-interactive flows remain clean (no noisy animation artifacts in captured output).
- [ ] Add tests for non-interactive behavior and any helper logic; avoid brittle timing-based tests.
- [ ] Run `python3 -m unittest` and `python3 scripts/verify.py --skip-bundle`.

## Notes / Design Decisions
- Prefer subtle, informative status over flashy animations.
- Never let a spinner corrupt prompt input or piped output.
- Avoid adding new runtime dependencies for animations.

## Verification (2026-12-08)
- Added shared `ui.status()` spinner helper (auto-disabled on non-TTY).
- Spinner/status used for catalogue crawling (`api/crawl.py`), link resolution/choice-page loading (`api/resolve.py`), explore fan-out (`app.py`), and download execution (`media.py`).
- Kept `--print-url` path clean (returns before download/play summary actions).
- Verified: `./.venv/bin/python -m unittest discover -s tests` (189 OK), `./.venv/bin/python scripts/verify.py --skip-bundle`.
