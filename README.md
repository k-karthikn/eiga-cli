# eiga-cli

Source-neutral terminal runtime for discovering and resolving media via extensions.

`eiga-cli` is a generic core: it handles CLI/config/prompts/scraping helpers, extension loading, and media handoff. Source/catalogue logic lives in external extensions that you install or point to explicitly.

## What gets installed

- **Base Python package** (`pip install eiga-cli`): source-neutral runtime with no player or BitTorrent dependency.
- **Official release binaries**: bundled with the optional embedded player and BitTorrent (`libtorrent`) support. This capability is deliberate; it is not required by the core runtime.
- **Default POSIX source install** (`install.sh --channel source`): syncs the `player` extra, so it also includes the embedded player and BitTorrent support (except on Termux, where the torrent engine is skipped).

If you want a runtime without playback/torrent capability, install the base package only and skip the `player` extra.

## Install

Python 3.10+ is supported for the base runtime. The optional embedded player/torrent stack may have narrower platform/wheel support depending on the build/profile.

Linux/macOS:

```bash
curl -fsSL https://raw.githubusercontent.com/k-karthikn/eiga-cli/main/install.sh | bash
```

Windows (PowerShell):

```powershell
irm https://raw.githubusercontent.com/k-karthikn/eiga-cli/main/install.ps1 | iex
```

The default binary channel supports Linux x86_64/aarch64 and Windows x86_64. macOS and Termux install from source (`--channel source`; macOS auto-selects it).

For source installs, version pinning, installer flags, install paths, `self update`/`self uninstall`, package-manager notes, and troubleshooting, see [docs/installation.md](docs/installation.md).

### Development from a checkout

```bash
git clone https://github.com/k-karthikn/eiga-cli.git
cd eiga-cli
python -m pip install .
eiga-cli --help
```

With [uv](https://docs.astral.sh/uv/): `uv sync --extra player` then `uv run eiga-cli --help` for a source checkout with embedded playback; base `uv sync` installs the runtime without the optional embedded player. Playback uses an installed mpv/VLC, and embed pages open in your system browser, so no webview or GTK/WebKit packages are needed.

To build and install the managed binary from a checkout, use `./install.sh --build-from-source`; it fails the bundle guard rather than installing a broken binary. Official release binaries are built with torrent support enabled (`--require-torrent` in the bundle guard); the base Python package does not depend on it. Windows uses `install.ps1 -BuildFromSource`.

Termux has no published binary; see [docs/installation.md](docs/installation.md#development-from-a-checkout) for the source install steps.

## Extensions

Core commands are generic; source commands come from extensions.

```bash
eiga-cli --list-extensions
eiga-cli --extension-info <id>
```

Point core at an extensions directory explicitly (local checkout, installed dir, or custom path):

```bash
eiga-cli --extensions-dir /path/to/extensions --list-extensions
```

Or set `extensions_dir` in config / `EIGA_EXTENSIONS_DIR`.

To install extensions into the default extensions directory:

```bash
eiga-cli extensions install /path/to/extensions
eiga-cli extensions install https://github.com/<owner>/<extensions-repo>.git
eiga-cli extensions list
eiga-cli extensions update --all
eiga-cli extensions remove <id>
```

Extensions run as Python code in-process. Install/update only sources you trust. In non-interactive installs, pass `--yes` (or set `EIGA_TRUST_EXTENSIONS=1`) after reviewing the source.

See [docs/extension-distribution.md](docs/extension-distribution.md) for
version/API compatibility, pinning and update behavior.

Example (after installing an extension that provides a command named `example`):

```bash
eiga-cli example -s "query"
eiga-cli example --latest
```

If no extensions are installed, core still starts and shows help / extension status.

## Global search

Search every installed extension at once by passing a query without a command:

```bash
eiga-cli -s "query"
eiga-cli -s "query" -y 2024
```

Results appear as one flat list labelled `[source] title`, with a coverage
summary showing which sources answered, timed out, or failed.

`-y/--year` is passed to providers that declare year support. Aggregator
extensions are skipped during global search so their results do not duplicate
the sources they combine. If no search provider is installed, core prints an
install hint.

## Playback and downloads

- Download is the default action.
- `--play` hands the resolved URL to the embedded player runtime when that optional runtime is installed.
- Media downloads use `yt-dlp`/`ffmpeg`/browser options (as selected by core).
- Magnet links (when returned by an extension) can be handed to the OS handler for download; in-player magnet playback depends on player/runtime support.
- `eiga-cli --player-version` reports the embedded player version.

### Choosing the player

The bundled player (eiga-player 0.3.0) picks a target per URL instead of always
opening a bundled window:

- Direct media/HLS plays with an installed media player (VLC, mpv, MPlayer,
  FFplay, Celluloid, and others where detected) or the loopback browser player.
- Embed/watch pages always open in your system browser.
- When more than one target can play a URL and no default is saved, the player
  shows a numbered menu on the terminal (Enter accepts, `q` cancels).
- No GTK, WebKitGTK or WebView2 runtime is needed.

Choose for one run, and manage the saved default:

```bash
eiga-cli -p --player mpv "..."     # or --vlc / --mpv
eiga-cli -p --ask "..."            # show the menu even with a default saved
eiga-cli -p --no-ask "..."         # never prompt; use the default or first target

eiga-cli --default-player mpv      # save a default (vlc, browser, or any detected player)
eiga-cli --default-player none     # clear it; the menu comes back
eiga-cli --player-config           # show the player config file and saved default
```

The saved default lives in `~/.config/eiga-player/config.toml`
(`%APPDATA%\eiga-player\config.toml` on Windows) and is shared with the
standalone `eiga-player` binary. It is only used when it can actually play the
request.

The binary also accepts internal player shim flags (`--_yt-dlp`, `--_play`) used by the embedded player/runtime.

### If `--play` says the embedded player is not installed

This means the Python player runtime (`eiga_player`) is missing from the environment that is running `eiga-cli` (common after updating a source install, or when using a base-only env).

- **Source checkout (uv):** `uv sync --extra player`
- **Managed source install (`self update` / install.sh source):** re-sync the app env:
  - Linux/macOS: `uv sync --no-dev --extra player --project ~/.local/share/eiga-cli/app`
  - Termux: `uv sync --no-dev --extra player --no-install-package libtorrent --project ~/.local/share/eiga-cli/app`
- **pip/venv install:** `pip install "eiga-cli[player]"`
- **Workaround:** use `--print-url` or `--download` instead of `--play`

Note: the `eiga-player` binary name is different from the Python module `eiga_player` used by `--play`.

## Configuration

Config is core-only (v2). Runtime settings:

- `extensions_dir`
- `download_path`
- `headers`
- `cache_ttl_seconds`
- `extensions.<id>` (per-extension settings/default overrides)

Default config locations:

- Source checkout: `config/config.json` (this repo)
- User config: `~/.config/eiga-cli/config.json` (Linux) / `%APPDATA%\eiga-cli\config.json` (Windows)

See [docs/configuration.md](docs/configuration.md).

## Docs

- [docs/README.md](docs/README.md) — docs index
- [docs/extensions.md](docs/extensions.md) — using/writing extensions
- [docs/extension-distribution.md](docs/extension-distribution.md) — installing/updating extensions
- [docs/extension-api.md](docs/extension-api.md) — extension API
- [docs/extension-manifest.md](docs/extension-manifest.md) — manifest schema
- [docs/cli.md](docs/cli.md) — CLI behavior
- [docs/architecture.md](docs/architecture.md) — runtime architecture
- [docs/migration.md](docs/migration.md) — old flags/config -> extension model
- [docs/verification.md](docs/verification.md) — tests/checks
- [docs/acceptable-use.md](docs/acceptable-use.md) — acceptable use policy
- [SECURITY.md](SECURITY.md) — security reports and takedown contact

## Disclaimer

This project does not host or bundle media sources. It is a generic runtime for extensions. Use it only with content/sources you are legally allowed to access, and follow applicable laws and third-party terms. See the [Acceptable Use Policy](docs/acceptable-use.md) and [security/takedown policy](SECURITY.md).

Licensed under the [MIT License](LICENSE).
