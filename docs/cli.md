# CLI behavior

Source of truth: `src/argparser.py`, `main.py`, `README.md`,
`tests/test_argparser.py`, `tests/test_main.py`.

## Flags as implemented

| Flag | Effect |
| --- | --- |
| `--localized` | Selects the redacted-source provider; required unless `--english` is given (confirmed by the project owner: mandatory, no default) |
| `--english` | Selects the redacted-source English movie catalogue; requires `--search` |
| `--localized --localized -s MOVIE` | Searches **both** localized catalogues (redacted-source + redacted-source) and merges the results; `-y` is optional |
| `--localized --latest` | Uses the redacted-source home endpoint's latest-release cards |
| `-s`, `--search MOVIE...` | Search words joined with spaces into one query |
| `-y`, `--year YEAR` | Passed to the provider; requires `--search` |
| `-p`, `--play` | Play via `Media.stream()` |
| `-d`, `--download` | Download via `Media.download()` (default when neither is given) |

`-p` and `-d` are in one `argparse` mutually exclusive group. The positional
`list-latest` / `list-localized` commands no longer exist.

## Validation in `ArgParse.parse()`

Each condition calls `self.parser.error(...)`:

1. Neither `--localized` nor `--english` →
   `Choose a source with --localized or --english (add --localized with --localized for redacted-source).`
2. `--english` and `--localized` together → `--english cannot be combined with --localized.`
3. `--english` and `--localized` together → `--english cannot be combined with --localized.`
4. `--english` and `--latest` together → `--english --latest is not supported yet.`
5. `--localized` and `--latest` together → `--localized --localized --latest is not supported yet.`
6. `--latest` with `--search` or `--year` → `--latest cannot be combined with --search or --year.`
   Confirmed by the project owner: the latest list is very small, so search/year
   are not useful there.
7. `--year` without `--search` → `--year requires --search.`
8. `--english` without `--search` → `--english requires --search.`
9. `--localized` without `--search` → `--localized requires --search.`
10. No `--search` and no `--latest` →
    `Enter --localized --search MOVIE, --english --search MOVIE or --localized --latest.`

A bare `--localized --localized` is rejected, per the project owner. `--localized` requires
a query, while `-y` stays optional beside it. `--english` is an alternative
source flag, not an extra filter: it must be used alone, and `-y` is optional
beside its required query.

`--localized --localized -s MOVIE` uses `DubbedProvider`, which queries the redacted-source
localized catalogue and the redacted-source catalogue in parallel and returns one merged
list. Choices are tagged `[redacted-source]` / `[redacted-source]`. Duplicate titles from the
two sources are both kept. If one source raises `ScrapeError`, a warning is
printed and results from the other source are used.

## Examples from `README.md`

```bash
eiga-cli --localized -s leo -y 2023
eiga-cli --localized --localized -s "Spider Man"
eiga-cli --localized --localized -s virus -y 2026
eiga-cli --english -s "Spider Man"
eiga-cli --english -s avatar -y 2009
eiga-cli --localized -s vikram --play
eiga-cli --localized --latest
```

## Exit codes from `main.py`

- `0` — `run()` returned success, i.e. `Media.process()` returned `True`.
- `1` — `Media.process()` returned `False`, or a `ScrapeError`/`ValueError`
  reached `main()` and was printed in red.
- `130` — `KeyboardInterrupt`.

`--help` exits during `ArgParse().parse()`, before `Config()` and before any
network request (also noted in `main.py`).

## Language flags

`--localized` and `--english` are the implemented language/provider flags. `--english`
searches native English movies in the redacted-source catalogue; the project owner also
plans `--english --localized` for English localized movies and further languages in the
same pattern. `--english --localized` is deliberately rejected for now; see
[providers.md](providers.md).
