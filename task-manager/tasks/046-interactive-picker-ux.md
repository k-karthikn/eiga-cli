# Task: Interactive picker and stream-prompt UX

- **Status:** DONE
- **Created:** 2026-12-07
- **Parent:** 031
- **Repos:** `eiga-cli` + `extensions`
- **Depends on:** 036, 042
- **Milestone:** v1.1 (UX)
- **Branch:** `feat/search-quality`

## Objective

Make interactive selection predictable and honest when a filter matches nothing, and make
the redacted-source `--play` stream choice understandable.

Observed:

```text
? Select a result (type to filter): 2026  0/18
? Select a result (type to filter): None
Selection cancelled.
```

The `None` is not an empty search result; it is InquirerPy returning no selection when Enter
is pressed with a zero-match filter. Core currently treats that as cancellation. Separately,
`eiga-cli redacted-source -s "spiderman" --play` asks `Which stream do you want?` with minimal context;
Ctrl-C produces the generic `Interrupted.`

## Scope

- Core `eiga_cli/api/prompts.py`:
  - Make `choose_search_result` / `choose_link` keep prompting when the fuzzy prompt
    returns `None` because the filter has no matches.
  - Show a clear `No matches — clear the filter, or Ctrl-C to cancel` message.
  - Treat only `KeyboardInterrupt`/`EOFError` as cancellation.
  - Ensure `SelectionCancelled` carries a useful reason; do not collapse “cancel” and
    “no selection” into one message.
- Core `eiga_cli/app.py`:
  - Print the cancellation reason where useful, without a traceback.
  - Keep `--print-url`/non-TTY auto-selection unchanged.
- Extensions `redacted-source/eiga_ext_yts/streams.py`:
  - Reword choices, e.g. `Play via web stream` / `Play via magnet/torrent`.
  - Provide a sensible default and skip the prompt when only one viable path exists.
  - Treat Ctrl-C as `Playback cancelled.` rather than the generic `Interrupted.`
- Tests:
  - Fake prompt returning `None` once, then a selection: picker recovers.
  - Zero matches followed by Ctrl-C: cancellation with the right message.
  - Non-TTY path still picks the top result.
  - redacted-source stream prompt labels/defaults (mock prompt).
- Docs: note that `--print-url` is the non-interactive path; describe the stream choice.

## Steps / checklist

- [x] Loop/re-prompt on zero-match `None`
- [x] Add explicit no-match message
- [x] Preserve Ctrl-C/EOF cancellation semantics
- [x] Improve `SelectionCancelled` messaging
- [x] Reword/default the redacted-source stream prompt
- [x] Add prompt and routing tests
- [x] Update CLI/docs notes

## Acceptance (DoD)

- [x] Enter with a zero-match filter does not cancel the command; it prompts again.
- [x] Ctrl-C still cancels cleanly with a clear message.
- [x] `eiga -s "spiderman" --print-url` and other non-TTY paths are unchanged.
- [x] The redacted-source stream prompt clearly explains web vs magnet, and one option is default.
- [x] Ctrl-C at the stream prompt says playback was cancelled.
- [x] Tests green in both repos.

## Notes / constraints

- Do not make the picker mandatory after a real Ctrl-C.
- Keep the picker primitive shared; do not fork a separate fuzzy implementation for explore.
- The `None` symptom is a picker issue, not evidence that the provider returned nothing.
- The truncation bug that produced `0/18` is fixed in 042; this task covers the prompt
  behaviour itself.

## Verification

- [ ] `uv run --no-sync python -m unittest discover -s tests -v`
- [ ] Extensions: `python -m unittest discover -s tests -v`
- [ ] Manual: type a non-matching filter, press Enter, then clear and select
- [ ] Manual: `eiga redacted-source -s "spiderman" --play`, inspect the stream prompt, Ctrl-C

## Result

- `choose_link`/`choose_search_result` now re-prompt on zero-match Enter (`None`) with a clear message; only Ctrl-C/EOF cancels.
- `SelectionCancelled` reason is surfaced by the CLI (`Playback cancelled.` etc.).
- redacted-source stream prompt reworded with default web option and Ctrl-C handling.
- Added core prompt tests and redacted-source prompt-label/cancel test; extension tests pass.
