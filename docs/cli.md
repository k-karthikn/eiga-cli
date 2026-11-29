# CLI behavior

Source of truth: `src/argparser.py`, `main.py`, `README.md`,
`tests/test_argparser.py`, `tests/test_main.py`.

## Flags as implemented

| Flag | Effect |
| --- | --- |
| `--player-version` | Prints `eiga-player <embedded version>` and exits before config/network setup |
| `--localized` | Selects the redacted-source provider; required unless `--english` is given (confirmed by the project owner: mandatory, no default) |
| `--english` | Selects the redacted-source English movie catalogue; requires `--search` |
| `--redacted-source` | Selects the redacted-source movie/series magnet catalogue; requires `--search`; release picker is grouped by quality (best-seeded first) |
| `--localized --localized -s MOVIE` | Searches **both** localized catalogues (redacted-source + redacted-source) and merges the results; `-y` is optional |
| `--localized --latest` | Uses the redacted-source home endpoint's latest-release cards |
| `-s`, `--search MOVIE...` | Search words joined with spaces into one query |
| `-y`, `--year YEAR` | Passed to the provider; requires `--search` |
| `-p`, `--play` | Play via the embedded eiga-player (VLC → mpv → player window → browser); redacted-source magnets are streamed locally by the player's bundled libtorrent engine |
| `-d`, `--download` | Download via `Media.download()` (default when neither is given); magnet downloads go to the OS torrent handler without starting the player |

`-p` and `-d` are in one `argparse` mutually exclusive group. The positional
`list-latest` / `list-localized` commands no longer exist.

## `--redacted-source` interactive flow

1. Pick a movie or series from search results.
2. Download is the default (also selected with `--download`/`-d`): a movie with
   magnets goes straight to the release picker, with no stream question. With
   `--play`/`-p`, a movie that also has a playable embed asks **Magnet stream**
   or **Web stream**.
3. For a series, pick **Season / whole-show packs** or **Individual episodes**.
4. An episode with a standalone file behaves the same: download mode takes the
   magnet; play mode offers **Magnet stream** or **Web stream**. Titles with no
   download are labelled `[watch only]` and open Web stream directly when picked;
   episodes with no stream available offer the series packs.
   Web stream uses the best dedicated embed from the page's server list (with a
   best-effort dead-server check), falling back to packs or an explicit
   ad-backed server choice; Magnet stream streams the raw `magnet:` link locally
   inside the embedded player. Download mode never starts the player and hands the
   magnet to the OS torrent handler instead.
5. If several torrent files exist, pick a quality group (with counts) and then a
   release, sorted by seed count.

Picker entries otherwise show the site's original titles without bracketed tags;
only `[watch only]` is added when there is no download. Quality groups and the
stream choice are handled by the prompts above.

## Validation in `ArgParse.parse()`

Each condition calls `self.parser.error(...)`:

1. Neither `--localized`, `--english` nor `--redacted-source` →
   `Choose a source with --localized, --english or --redacted-source (add --localized with --localized for redacted-source).`
2. `--redacted-source` with `--localized`, `--english`, `--localized` or `--latest` → rejected as an
   unsupported combination.
4. `--english` and `--localized` together → `--english cannot be combined with --localized.`
5. `--english` and `--localized` together → `--english cannot be combined with --localized.`
6. `--english` and `--latest` together → `--english --latest is not supported yet.`
7. `--localized` and `--latest` together → `--localized --localized --latest is not supported yet.`
8. `--latest` with `--search` or `--year` → `--latest cannot be combined with --search or --year.`
   Confirmed by the project owner: the latest list is very small, so search/year
   are not useful there.
9. `--year` without `--search` → `--year requires --search.`
10. `--english` without `--search` → `--english requires --search.`
11. `--localized` without `--search` → `--localized requires --search.`
12. `--redacted-source` without `--search` → `--redacted-source requires --search.`
13. No `--search` and no `--latest` →
    `Enter --localized/--english/--redacted-source --search MOVIE or --localized --latest.`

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
eiga-cli --redacted-source -s "spider man 2026"
eiga-cli --redacted-source -s jjk -y 2020
eiga-cli --localized -s vikram --play
eiga-cli --localized --latest
```

## Exit codes from `main.py`

- `0` — `run()` returned success, i.e. `Media.process()` returned `True`.
- `1` — `Media.process()` returned `False`, or a `ScrapeError`/`ValueError`
  reached `main()` and was printed in red.
- `130` — `KeyboardInterrupt`.

`--help` and `--player-version` exit during `ArgParse().parse()`, before
`Config()` and before any network request (also noted in `main.py`).

Player statuses are mapped inside `src/player.py` to the booleans that produce
these codes: `0` → playback launched; `1` (launch failed, or no playback path
worked in an explicit foreground run), `2` (bad player arguments) and `130`
(interrupt) → error/interrupt handling in `main()`. With eiga-player 0.2.4's
default detached mode, `0` means the background child started; a later playback
failure is reported in that child's log, not as eiga-cli's exit code.

## Embedded player

There is no companion player executable. `Media` hands the final URL to
`src/player.play()`, which calls `eiga_player.cli.main()` in-process with
`--kind media|stream|magnet`. The player now detaches by default: it starts a
background child that owns the stream and player window, prints its PID and log
path, and lets the terminal return. The frozen binary re-enters itself with the
internal `--_play` flag for that child. Play-mode magnets use `--kind magnet`, which
streams them locally through the player's bundled `libtorrent` engine; download
mode never calls the player and uses the OS torrent handler directly. Stream URLs
keep their fragment (redacted-source passes a dedicated embed URL, not a `#watch` page);
Referer/Cookie are passed as dedicated player flags and other headers as
`--header`. Ordered alternates from the provider become repeatable `--fallback`
URLs; the player tries them only after a detectable failure, and the last
candidate still gets the system-browser handoff.
On Termux, aarch64 and Linux hosts without a usable
GTK/WebKit2/Soup backend the bridge sets `EIGA_NO_WEBVIEW=1`, so the player skips
the native webview and uses its browser fallback without pywebview import
tracebacks. The binary also accepts the internal `--_yt-dlp` and `--_play` flags before
normal parsing: the former runs the bundled `yt_dlp` module for mpv's shim, the
latter serves the player's detached playback child. Neither is a source-selection
flag.

## Language flags

`--localized`, `--english` and `--redacted-source` are the implemented provider flags; redacted-source is a
movie/series magnet catalogue rather than a language catalogue. `--english`
searches native English movies in the redacted-source catalogue; the project owner also
plans `--english --localized` for English localized movies and further languages in the
same pattern. `--english --localized` is deliberately rejected for now; see
[providers.md](providers.md).
