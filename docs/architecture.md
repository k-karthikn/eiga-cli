# Architecture

## Runtime flow

1. `main.py` delegates to `eiga_cli.app.main()`.
2. Core loads config (`eiga_cli/config.py`) and resolves one or more extension
   directories (`--extensions-dir` repeatable, `EIGA_EXTENSIONS_DIR`, config
   `extensions_dirs`/`extensions_dir`, repo-local `./extensions`, platform
   default).
3. Built-ins short-circuit before extension loading where possible:
   `-V/--version`, `extensions ...`, and `self ...`.
4. `eiga_cli.extensions.loader` discovers manifests, validates API/deps, imports
   modules, and registers commands and search providers.
5. `eiga_cli.cli` parses global args and the selected extension command. A
   leading `-s/--search` routes to global search instead of a command, even when
   the query text matches a command or alias.
6. Core builds an `ExtensionContext` (HTTP client, scraper, cache, prompts,
   settings, console/log, data/cache dirs).
7. The extension handler runs and returns a `MediaRequest`; a global-search
   provider may instead return a `SearchResult` list, and core resolves the
   selected result (provider `resolve()` or the generic `resolve_chain`).
8. Core (`eiga_cli.media.Media`) performs play/download handoff (embedded
   player / yt-dlp / ffmpeg / browser / OS magnet handler).

`--print-url` stops after resolution and prints the final URL.

## Modules

| Module | Responsibility |
|---|---|
| `eiga_cli/app.py` | Bootstrap, built-in dispatch, extension info, context construction, result handling. |
| `eiga_cli/cli.py` | Global args and dynamic command placeholders. |
| `eiga_cli/config.py` | Core config v2 and path resolution (`extensions_dirs`, download path, headers, cache TTL, search limits). |
| `eiga_cli/explore.py` | Pure fan-out/merge engine for global search: per-source timeout, coverage, ranking, dedupe, truncation stats. |
| `eiga_cli/extensions/` | Manifest validation, loader, registry (commands + search providers), context, and install/verify/update/remove manager. |
| `eiga_cli/api/` | Public extension SDK (`types`, `source`, `fetch`, `crawl`, `resolve`, `prompts`, `cache`, `matching`, `remote`, `errors`). |
| `eiga_cli/media.py` | Filename safety, download tool selection, player delegation. |
| `eiga_cli/player.py` | Optional embedded `eiga-player` argv mapping (including 0.3.0 player selection) and status handling (lazy import; clear error when the player extra is missing). |
| `eiga_cli/self_cmd.py` | Built-in `self` command surface (`info`, `check-update`, `update`, `rollback`, `uninstall`). |
| `eiga_cli/selfmanage/` | Install metadata, release/target resolution, package-manager detection, update lock, and update/uninstall execution. |
| `eiga_cli/ui.py` | Rich console output helpers and status formatting. |
| `eiga_cli/logger.py`, `utils.py`, `version.py` | Logging, safe-value/header helpers, canonical version and API/player version lookup. |

## Global search

`eiga_cli/app.py` builds one `SearchTask` per non-aggregate search provider and
runs them through `eiga_cli/explore.py`:

1. `fan_out` runs providers concurrently with a per-source timeout; one slow or
   failing source never blocks the others.
2. `merge_with_stats` filters, deduplicates by URL, ranks deterministically, and
   applies `search.per_source` / `search.max_results` caps.
3. Core renders the coverage line (`✓ Source 8`, `✗ Source (timeout)`), the
   merged `[source] title` list, and any truncation note.
4. The selected result is resolved by its provider's optional `resolve()` or by
   the generic `resolve_chain`.

## Built-in vs extension commands

- `extensions` and `self` are owned by core and handled before normal extension
  loading. Extensions cannot register those names.
- `explore` is the explicit form of global search; passing `-s` with no command
  is the implicit form.
- Everything else under `COMMAND` is registered by extensions at startup.

## Boundaries

- Core is source-neutral: no site selectors/domains/endpoints.
- Extensions own source discovery, parsing, and URL resolution.
- Extensions return `MediaRequest`; they do not call download/player internals.
- Extension code runs in-process only when loaded; the installer copies and
  validates files without importing them.
