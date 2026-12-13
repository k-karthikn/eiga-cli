# Release notes

## 1.1.0 (eiga-player 0.3.0: per-URL player selection)

- Bundled player upgraded from 0.2.17 to **eiga-player 0.3.0**, whose headline
  change is choosing a target per URL: installed media players (VLC, mpv,
  MPlayer, FFplay, Celluloid and others where detected) for direct media, and
  the system browser for embed/watch pages.
- The built-in native webview is gone upstream: no `pywebview`, PyGObject,
  GTK/WebKitGTK or WebView2 runtime is imported, bundled, or required. This
  removes the `player-webview` extra, the `--with-webview` /
  `--allow-browser-only` installer switches, the `EIGA_PLAYER_WEBVIEW` /
  `EIGA_NO_WEBVIEW` environment variables, and the GTK/WebKit build packages
  from CI and the release workflow. Release binaries are smaller and the single
  Linux build now works on any host with glibc 2.35+.
- New playback flags: `--player NAME`, `--vlc`, `--mpv`, `--ask`, `--no-ask`,
  `--default-player NAME`, and `--player-config`. When more than one player can
  play a URL and no default is saved, eiga-player shows a numbered menu on the
  terminal; saved defaults live in `~/.config/eiga-player/config.toml` and are
  shared with the standalone `eiga-player` binary.
- The bundle guard now verifies the new player modules (`choose`, `config`,
  `players`) in addition to the existing player/torrent/TLS checks, and accepts
  a Python that statically links OpenSSL (no separate `libssl`/`libcrypto` in
  the archive, as with uv's standalone builds) while still requiring them when
  `_ssl` ships as a shared extension.
- `--help` no longer mistakes a player-flag value (for example the `mpv` in
  `--player mpv`) for a command name.

## 1.0.0 (ownership, policy, and integrity refresh)

- Reframed the project as a source-neutral, extension-driven runtime with
  explicit ownership/metadata refresh for the 1.0.0 release.
- Added an Acceptable Use Policy (`docs/acceptable-use.md`) and a documented
  security / illegal-or-infringing-content reporting route (`SECURITY.md`), and
  linked them from the README.
- Hardened distribution/install integrity: release/install/self-update flows
  verify published checksums (`SHA256SUMS`), and PKGBUILD checksums are pinned
  for release artifacts. The release workflow can also attach a minisign
  signature (`SHA256SUMS.minisig`) when signing is configured; checksums provide
  integrity, signatures provide authenticity (see `docs/verification.md`).
- Hardened extension trust workflow: installs record the resolved git commit and
  a tree SHA-256 checksum, and `eiga-cli extensions verify` reports tampering or
  drift against the recorded checksum.
- Clarified capability/distribution disclosure: the base package is neutral, but
  official binaries and the default POSIX source install include the optional
  player/torrent-capable runtime; use the base/minimal install paths where a
  torrent-free runtime is required.

## 0.10.2 (playback runtime patch)

- Source-channel `self update` now re-syncs the app environment with the optional
  player extra (`uv sync --no-dev --extra player`; pip fallback installs
  `eiga-cli[player]`), fixing `--play` failing with `No module named 'eiga_player'`
  after an update.
- Documentation now explains the optional `[player]` extra, the difference between
  the `eiga-player` binary and the `eiga_player` Python module, and how to repair a
  source install that lost the player runtime.

## 0.10.0 (search quality v1.1)

- Global search no longer drops provider results at 15 per source by default:
  defaults are `search.per_source=50`, `search.max_results=200` (`0`/`null` disables).
  Coverage reports truncation truthfully (e.g. `source 26 (15 shown)`).
- Catalogue title matching is smarter by default (`search.matching=smart`):
  handles `spiderman`/`spider-man`, token-order variants, and conservative typos;
  `strict` restores legacy substring matching.
- Catalogue crawling fetches pages concurrently with a bounded limit
  (`search.crawl_concurrency`, default 4) while preserving deterministic order.
- Transient HTTP 429/5xx/transport failures are retried with bounded backoff and
  `Retry-After` support; 403/404 are not retried.
- Picker no-match Enter re-prompts instead of cancelling; Ctrl-C cancels cleanly.
  source play prompt clarifies web stream vs magnet/torrent and reports playback cancel.

## 0.8.0 (extension-runtime refactor)

> Draft for **0.8.0**. Validate live/manual behavior before publishing.

## Breaking changes

- **Source-specific CLI flags removed from core.** Old flags such as legacy source-specific provider flags, and provider-coupled `-s/-y/--latest` top-level usage are no longer part of the core parser. Use extension commands instead (see migration).
- **Core is source-neutral.** `eiga_cli/` and `config/config.json` contain no site/provider-specific domains, selectors, or endpoints. Source logic lives in extensions.
- **Config schema is v2.** Core config now uses `schema_version`, `extensions_dir`, `download_path`, `headers`, `cache_ttl_seconds`, and `extensions.<id>`. Old provider keys (`domains`, `endpoints`, `junk_titles`) are ignored by core.
- **Provider implementations and legacy `src/` shims removed from core.** `src/providers/*` provider classes are gone, and the remaining `src/*` re-export shims were removed in **0.8.0**. Import from `eiga_cli` / `eiga_cli.api` (see the mapping in [migration.md](migration.md#legacy-import-shims-removed-in-080)).

## Added

- Extension runtime: manifest discovery/validation, command registration, dependency ordering, and `ExtensionContext`.
- Public extension SDK: `eiga_cli.api` (`MediaRequest`, `Link/Page`, `Scraper`, prompt/cache/resolve helpers, errors).
- Built-in extension manager command: `eiga-cli extensions install|list|update|remove`.
- New extension-focused docs: architecture, CLI, API, manifest, starter, distribution, migration, verification.
- Reference source extensions were moved to a separate extensions repository.

## Migration summary

| Old | New |
|---|---|
| `eiga-cli --legacy-source -s ...` | `eiga-cli <extension-command> -s "query" -y 2023` |
| `eiga-cli --legacy-latest` | `eiga-cli <extension-command> --latest` |
| old source-specific flags | extension command + extension-owned flags |
| `--download/--play` (core) | unchanged global behavior |


Install extensions into the configured extensions dir:

```bash
eiga-cli extensions install https://github.com/<owner>/<extensions-repo>.git
eiga-cli --list-extensions
```

See [migration.md](migration.md) and [extension-distribution.md](extension-distribution.md).

## Compatibility / deprecations

- Supported Python: 3.10–3.13.
- `src/*` imports were removed in 0.8.0; use `eiga_cli` / `eiga_cli.api` (see the [migration mapping](migration.md#legacy-import-shims-removed-in-080)).
- The old `src.argparser.ArgParse` and `src.providers` shims are gone in 0.8.0 as well.
- Live/manual playback and real-site verification remain maintainer-run before release.
