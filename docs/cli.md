# CLI behavior

Source of truth: `eiga_cli/cli.py`, `eiga_cli/app.py`, `eiga_cli/self_cmd.py`,
`eiga_cli/extensions/manager.py`, and extension `register()` /
`configure_parser()` functions.

## Core model

`eiga-cli` is a source-neutral runtime. Core parses global flags and loads
extensions; extensions register subcommands. `extensions`, `self`, and
`explore` are built in and cannot be registered by an extension.

## Global flags

| Flag | Effect |
|---|---|
| `-h`, `--help` | Show global help and discovered extension commands |
| `-V`, `--version` | Print `eiga-cli` version/channel/executable install info and exit |
| `--player-version` | Print embedded `eiga-player` version and exit |
| `-p`, `--play` | Resolve then play/stream via embedded player (requires optional player runtime) |
| `-d`, `--download` | Resolve then download (default) |
| `--print-url` | Resolve and print the final URL, then exit (no download/play) |
| `--player NAME` | Playback target for this run (`auto`, `browser`, `vlc`, `mpv`, or any detected player key) |
| `--vlc` / `--mpv` | Shorthand for `--player vlc` / `--player mpv` |
| `--ask` / `--no-ask` | Force or suppress the player-selection menu |
| `--default-player NAME` | Save `NAME` as the player default and exit (`none` clears it) |
| `--player-config` | Print the player config file and saved default, then exit |
| `--extensions-dir PATH` | Override extension directory for this run (repeatable; `os.pathsep` lists also accepted; first match wins on duplicate IDs) |
| `--list-extensions` | List discovered extensions and status |
| `--extension-info ID` | Show one extension's manifest/command details |
| `--no-extensions` | Skip extension loading |
| `--log-level {error,warning,info,debug}` | Logging verbosity (reserved/minimal) |

`-p` and `-d` are mutually exclusive. `--play`/`--download`/`--print-url` are
also accepted after an extension command and override the global intent.

### Player selection

Playback flags map to eiga-player 0.3.0's resolver. `--player NAME` (or the
`--vlc`/`--mpv` shorthands) overrides the saved default for one run; `--ask` and
`--no-ask` control the terminal menu. `--default-player` and `--player-config`
are standalone actions handled before extension loading, so they work without a
command. The default is stored by the player in
`~/.config/eiga-player/config.toml` (`%APPDATA%\eiga-player\config.toml` on
Windows) and shared with the standalone `eiga-player` binary.

## Built-in extension management

`extensions` is owned by core:

| Command | Effect |
|---|---|
| `eiga-cli extensions list [--json]` | List installed/discovered extensions and manifest-level status (does not load extension code) |
| `eiga-cli extensions verify [--json]` | Check installed files against the checksum recorded at install time |
| `eiga-cli extensions install SOURCE [--id ID]... [--ref REF] [--force] [--yes]` | Install from a local directory or git URL into the extensions dir |
| `eiga-cli extensions update ID` / `--all` | Reinstall from the recorded source |
| `eiga-cli extensions remove ID [--force]` | Remove an installed extension |
| `eiga-cli extensions dir` | Print the resolved primary extensions directory |
| `eiga-cli extensions dirs` | Print all configured extension directories |
| `eiga-cli extensions set-dir PATH` / `--clear` | Save a single extensions directory in config (replaces the list) |
| `eiga-cli extensions add-dir PATH` | Append an extensions directory to config (order preserved; first match wins) |
| `eiga-cli extensions remove-dir PATH` | Remove an extensions directory from config |

`SOURCE` may be one extension directory or a root containing several. Install
validates manifests and API ranges before copying, and records the source,
commit, and tree checksum in `<extensions_dir>/.eiga-installed.json` for
`update`/`verify`. See [extension-distribution.md](extension-distribution.md).

## Self-management

`self` is owned by core and handled before extension loading:

| Command | Effect |
|---|---|
| `eiga-cli self info [--json]` | Show version, channel, install metadata, manager, and paths |
| `eiga-cli self check-update [--version X.Y.Z] [--tag vX.Y.Z] [--pre] [--json]` | Check for a newer release without changing anything; exits `10` when an update is available |
| `eiga-cli self update [--version ...] [--tag ...] [--ref REF] [--pre] [--force] [--dry-run]` | Install the resolved update (no-op when current) |
| `eiga-cli self rollback [--dry-run]` | Restore the previous binary backup |
| `eiga-cli self uninstall [--purge] [--yes] [--dry-run]` | Remove a managed install; `--purge` also removes config/cache/extensions |

Package-manager installs are not mutated by `self update`; the command prints
the manager-specific upgrade command instead. See
[installation.md](installation.md#self-management-commands).

## Global search

When `-s/--search` is present and the first token is not a known command, core
runs a global search across every installed extension that registers a search
provider. `explore` is the explicit form:

```bash
eiga-cli -s "spider"
eiga-cli -s "spider" -y 2002
eiga-cli explore -s "spider"
```

A leading `-s` wins over a command or alias with the same spelling, so a
one-word query is never mistaken for a command. Behavior:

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
- `10` `self check-update` found an update (inspection result, not an error)
- `130` interrupted/cancelled

The internal flags `--_yt-dlp` and `--_play` are reserved for the embedded player/bundled shim and bypass normal CLI parsing.
