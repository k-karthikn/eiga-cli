# CLI behavior

Source of truth: `eiga_cli/cli.py`, `eiga_cli/app.py`, extension `register()`/`configure_parser()` functions.

## Core model

`eiga-cli` is a source-neutral runtime. Core parses global flags and loads extensions; extensions register subcommands.

## Global flags

| Flag | Effect |
|---|---|
| `--help` | Show global help and discovered extension commands |
| `--player-version` | Print embedded `eiga-player` version and exit |
| `-p`, `--play` | Resolve then play/stream via embedded player (requires optional player runtime) |
| `-d`, `--download` | Resolve then download (default) |
| `--print-url` | Resolve and print the final URL, then exit (no download/play) |
| `--extensions-dir PATH` | Override extension directory for this run |
| `--list-extensions` | List discovered extensions and status |
| `--extension-info ID` | Show one extension's manifest/command details |
| `--no-extensions` | Skip extension loading |
| `--log-level {error,warning,info,debug}` | Logging verbosity (reserved/minimal) |

`-p` and `-d` are mutually exclusive.

## Built-in extension management

`extensions` is owned by core and cannot be registered by an extension:

| Command | Effect |
|---|---|
| `eiga-cli extensions list [--json]` | List installed/discovered extensions and manifest-level status (does not load extension code) |
| `eiga-cli extensions install SOURCE [--id ID]... [--ref REF] [--force]` | Install from a local directory or git URL into the extensions dir |
| `eiga-cli extensions update ID` / `--all` | Reinstall from the recorded source |
| `eiga-cli extensions remove ID [--force]` | Remove an installed extension |

`SOURCE` may be one extension directory or a root containing several. Install
validates manifests and API ranges before copying, and records the source in
`<extensions_dir>/.eiga-installed.json` for `update`. See
[extension-distribution.md](extension-distribution.md).

## Global search

When `-s/--search` is present and no extension command is named, core runs a
global search across every installed extension that registers a search
provider:

```bash
eiga-cli -s "spider"
eiga-cli -s "spider" -y 2002
eiga-cli explore -s "spider"   # explicit form; same behavior
```

Behavior:

- Providers run in parallel with a per-source timeout. One slow or failing
  source never blocks the others.
- Output is one flat list labelled `[source] title`, preceded by a coverage
  summary such as `✓ SourceA 8  ✓ SourceB 5  ✗ SourceC (timeout)`.
- `-y/--year` is passed only to providers that declare year support.
- Aggregators (`aggregate=True`) are skipped during the global fan-out to avoid
  duplicate results; their own commands still work.
- Duplicate URLs are removed. By default each source contributes at most 50
  rows and the merged list is capped at 200 rows so the same result a named
  extension command can return is still reachable in the picker.
- Configure `search.per_source` / `search.max_results` in config (use `0` or
  `null` for no cap). When a cap hides rows, the coverage line reports it as
  `✓ Example 26 (15 shown)`.
- With no providers installed, core prints an install hint and exits non-zero.
- Non-interactive runs (no TTY) select the top ranked result; `--print-url`
  resolves without prompting.

See [extensions.md](extensions.md#global-search) for the user-facing overview and
[extension-api.md](extension-api.md#search-providers-api-11) for the provider
contract.

## Extension commands

Commands are registered by extensions at startup. Core does not ship source commands.

Examples (depends on installed extensions):

- `<source-command> -s/--search <query>`
- `<source-command> -y/--year <year>`
- extension-specific flags such as `--latest` (only if that extension defines them)

Command-specific flags are owned by the extension parser.

## Playback note

`--play` uses the embedded player Python runtime (`eiga_player`, installed via the optional `eiga-cli[player]` extra).
If you see `No module named 'eiga_player'`, install/sync the player extra or use `--print-url` / `--download`.
See [installation.md](installation.md#--play-says-embedded-player-runtime-is-not-installed--no-module-named-eiga_player).

## Exit behavior

- `0` success / help / info commands
- `1` runtime/extension/selection/media error
- `2` invalid CLI usage / unknown command/extension id
- `130` interrupted/cancelled

The internal flags `--_yt-dlp` and `--_play` are reserved for the embedded player/bundled shim and bypass normal CLI parsing.
