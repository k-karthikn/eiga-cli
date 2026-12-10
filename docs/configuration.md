# Configuration

Core config is v2 and source-neutral.

Source of truth: `eiga_cli/config.py`, `config/config.json`.

## Defaults

```json
{
  "schema_version": 2,
  "extensions_dir": null,
  "extensions_dirs": [],
  "download_path": "~/Downloads/",
  "headers": {
    "User-Agent": "eiga-cli/<version>"
  },
  "cache_ttl_seconds": 900,
  "search": {
    "per_source": 50,
    "max_results": 200,
    "matching": "smart",
    "crawl_concurrency": 4
  },
  "extensions": {}
}
```

`extensions_dirs` is optional and omitted from the built-in default until you
add a second directory.

## Fields

- `schema_version` — config schema version (`2`).
- `extensions_dirs` — ordered list of extension directories. When present it
  takes precedence over `extensions_dir`; the first match wins for duplicate
  extension IDs. Relative paths resolve from the config location (or repo root
  for `config/config.json` in this checkout).
- `extensions_dir` — single-directory form, kept for compatibility. It is used
  only when `extensions_dirs` is absent. Both forms can be overridden by
  `EIGA_EXTENSIONS_DIR` (a path list) or repeatable `--extensions-dir` flags.
  Set them explicitly to trusted directories; core does not bundle source
  extensions.
- `download_path` — default download directory.
- `headers` — default HTTP headers used by core requests (extension settings may add/override safe string headers).
- `cache_ttl_seconds` — catalogue cache TTL.
- `search.per_source` — max results kept per provider during global search
  (default `50`; `0` or `null` disables the cap).
- `search.max_results` — max total rows after merge (default `200`; `0` or
  `null` disables the cap). These are safety valves so the picker can still
  find a row the named extension command can return.
- `search.matching` — catalogue title matching mode: `smart` (default, tolerates
  missing spaces/punctuation, token order, and small typos) or `strict`
  (legacy contiguous normalized substring).
- `search.crawl_concurrency` — max concurrent catalogue pages per provider
  (default `4`, max `16`). Keep this conservative to avoid rate limits.
- `extensions` — per-extension settings object, keyed by extension id.

## Locations

- Source checkout (dev): `config/config.json`
- User config: `~/.config/eiga-cli/config.json` (Linux) / `%APPDATA%\eiga-cli\config.json` (Windows)
- Cache/data: `~/.cache/eiga-cli/` (Linux) / `%LOCALAPPDATA%\eiga-cli\` (Windows)
- Default extensions dir (no config/env): `~/.local/share/eiga-cli/extensions` (Linux) /
  `%LOCALAPPDATA%\eiga-cli\extensions` (Windows), or repo-local `./extensions/`
  when it exists in a source checkout.
- Installed-extension record: `<extensions_dir>/.eiga-installed.json` (written by
  `eiga-cli extensions install`; optional, safe to delete). See
  [extension-distribution.md](extension-distribution.md).

A non-frozen source checkout uses the repo `config/config.json` when present;
packaged/binary installs and checkouts without that file use the user config
path. Manage directory lists with `eiga-cli extensions dir`, `dirs`,
`set-dir`, `add-dir`, and `remove-dir` instead of editing by hand.

## Legacy keys

Old provider-specific keys (`domains`, `endpoints`, `junk_titles`) are ignored by core config. Move source-specific settings into the extension's own config/defaults or `extensions.<id>` settings.
