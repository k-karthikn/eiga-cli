# Task: Wire metadata disambiguation into explore

- **Status:** TODO
- **Created:** 2026-12-07
- **Parent:** 031
- **Repo:** `eiga-cli`
- **Depends on:** 036, 039
- **Milestone:** v2
- **Branch:** `feat/explore-v2`

## Objective

Insert the optional metadata stage into the explore pipeline: resolve → disambiguate →
fan out the chosen title/year → same picker/resolve. Preserve v1 behavior when metadata is
off or fails.

## Scope

- Pipeline: `if metadata enabled: candidates = search_metadata(...)`.
  - **0 candidates** → raw-query fan-out (v1 behavior) + note.
  - **1 candidate** → auto-proceed, echo `Using: <title> (<year>)`.
  - **many** → fuzzy picker (`Title (Year) · Type`, ranked; cap ~20 with `+N more`).
- `-y/--year` filters/short-circuits the metadata picker.
- **Non-interactive** (`--print-url` or no TTY): pick top-ranked candidate, log the choice,
  never prompt.
- Fan out using the chosen `title` (+ `year` where the provider declares support); fall back
  to the raw query if fan-out returns nothing.
- **Zero extensions**: metadata-only list + install hint; only watch/download blocked.
- Config respected: `metadata.provider=off` → exactly v1.

## Steps / checklist

- [ ] Add optional metadata stage before fan-out
- [ ] Disambiguation picker (0/1/many) with ranking + cap
- [ ] `-y` filter/short-circuit
- [ ] Non-interactive top-pick path
- [ ] Build provider query from chosen candidate (respect `supports`/`year_mode`)
- [ ] Zero-extension metadata-only mode
- [ ] Tests: 0/1/many, `-y`, non-interactive, metadata failure → raw fan-out, metadata off,
      zero-ext
- [ ] Ensure v1 path unchanged when metadata disabled

## Acceptance (DoD)

- [ ] Ambiguous query ("spider") prompts once, then fans out the chosen title.
- [ ] `-y` and non-interactive modes are deterministic.
- [ ] Metadata failure/off produces v1 behavior exactly.

## Notes / constraints

- Do not auto-pick among many candidates in interactive mode.
- Keep both pickers visually consistent (flat fuzzy, same prompt primitive).
- No source-specific logic in core.

## Verification

- [ ] `uv run --no-sync python -m unittest discover -s tests -v`
- [ ] Manual: `eiga -s "spider"`, `-y 2002`, `--print-url -s "spider"`, `metadata.provider=off`
