# Extension distribution and install UX

This page covers how users get extensions onto their machine, and the versioning
rules that keep extensions compatible with the core runtime.

## Model decision (MVP)

`eiga-cli` uses **explicit, user-driven installs** into the configured
extensions directory. There is no background updater and no remote registry yet.

| Model | Status | Tradeoffs |
|---|---|---|
| Point `extensions_dir` at a checkout | Supported | Zero install step; best for development. The path is machine-specific and breaks when the checkout moves. |
| Copy/clone directories by hand | Supported | Simple; users must know the layout, and updates are manual. |
| `eiga-cli extensions install <path-or-git-url>` | **MVP** | One command, validates the manifest, copies into the extensions dir, records the source for later updates. Requires `git` for URL sources. |
| Curated index/registry | Deferred | Best discovery/trust story; needs hosting, version resolution and signing decisions. |

The installer is deliberately small: it never imports extension code, so
installing an extension does not execute it. Code runs only when the extension
is loaded normally on a later `eiga-cli` run.

## Where extensions live

The installer writes to the same directory the runtime reads:

1. `--extensions-dir PATH` (repeatable; path lists accepted)
2. `EIGA_EXTENSIONS_DIR` (path list)
3. `extensions_dirs` in config (ordered; first match wins), then legacy `extensions_dir`
4. repo-local `./extensions/` (source checkout convenience)
5. platform default: `~/.local/share/eiga-cli/extensions` on Linux,
   `%LOCALAPPDATA%\eiga-cli\extensions` on Windows

## Commands

```bash
# From a local directory (a single extension or a root containing several)
eiga-cli extensions install /path/to/extensions-root

# Install only one extension from a multi-extension source
eiga-cli extensions install /path/to/extensions-root --id <id>

# From git, optionally pinned to a branch, tag, or commit SHA
eiga-cli extensions install https://github.com/<owner>/<extensions-repo>.git
eiga-cli extensions install https://github.com/<owner>/<extensions-repo>.git --ref v0.2.0
eiga-cli extensions install https://github.com/<owner>/<extensions-repo>.git --ref <commit-sha>

# Inspect what is installed (manifest-level; extension code is not loaded)
eiga-cli extensions list
eiga-cli extensions list --json

# Check installed files against the checksum recorded at install time
eiga-cli extensions verify
eiga-cli extensions verify --json

# Reinstall from the recorded source
eiga-cli extensions update <id>
eiga-cli extensions update --all

# Remove an installed extension
eiga-cli extensions remove <id>

# Inspect or change the configured extension directories
eiga-cli extensions dir
eiga-cli extensions dirs
eiga-cli extensions set-dir /path/to/extensions
eiga-cli extensions add-dir /another/trusted/dir
eiga-cli extensions remove-dir /another/trusted/dir
```

`install` replaces an existing extension only with `--force`; `update` always
replaces the recorded install. Until then, `eiga-cli --list-extensions` and
`--extension-info` show loaded state (including load errors).

### What install does

1. Resolves `SOURCE` as an existing directory or a git URL.
2. Finds extension directories (`eiga-extension.json`) and loads each manifest.
3. Rejects invalid manifests and incompatible `api` ranges **before copying**.
4. Copies each selected directory into `<extensions_dir>/<id>` using a staging
   directory, so a failed copy does not leave a half-written extension.
5. Records `source`, `source_type`, `ref`, `version`, resolved git `commit`, a
   tree `checksum`, and `installed_at` in `<extensions_dir>/.eiga-installed.json`.

Skipped automatically: `.git`, `__pycache__`, virtualenvs, caches and
`node_modules`. The state file is optional metadata; hand-copied extensions
still work and are reported with no source.

## Versioning and pinning

Two different versions matter:

- **Extension `version`** (semver in `eiga-extension.json`) — the extension's
  own release number.
- **`api`** — the core SDK range the extension expects (for example
  `>=1.1,<2.0`). Core exposes `API_VERSION` (`1.1` at the time of writing).

Rules:

- `install` refuses an extension whose `api` range does not include the core
  version, and explains both sides of the mismatch.
- The loader performs the same check at startup and reports
  `API mismatch: extension requires …, core provides …` per extension.
- `--ref <branch|tag|commit>` pins a git install. Tags and commit refs stay fixed;
  a branch ref moves when `update` re-clones it. Commit pinning works when the
  remote allows fetching that commit (some hosts restrict commit-SHA fetches).
- `update` re-reads the source recorded at install time. It does not follow a
  newer upstream default branch unless that is what the recorded ref points to.
- `.eiga-installed.json` acts as a lightweight lock/record file. It is safe to
  delete; doing so only disables `update` for extensions installed via the CLI.

Upgrading core can therefore invalidate installed extensions. Upgrade the
extension after core (or install a release with a matching `api` range); the
error identifies which side needs to move.

## Dependency and ordering notes

`requires` in a manifest names other extension ids. Install the whole source
repository (the default when it contains several extensions) so dependencies
such as a combined search extension and its underlying sources are present
together. Missing dependencies are reported by `--list-extensions` as blocked
extensions rather than crashing the CLI.

## Security scope

Extensions are Python code and run in-process when loaded, so installing one is
an explicit trust decision. The installer provides:

- a trust prompt; non-interactive installs/updates require `--yes` or
  `EIGA_TRUST_EXTENSIONS=1`,
- the resolved git commit recorded for git sources (pin reproducibly with
  `extensions install --ref <commit>`),
- a SHA-256 tree checksum recorded at install time; `eiga-cli extensions verify`
  (and `extensions list`) flags installed trees that no longer match.

Still out of scope: archive signing, a marketplace/registry or allowlist,
sandboxed execution, and an auto-update daemon. A checksum detects local
tampering or drift; it is not proof of authorship. Only install sources you
trust.

The checksum covers copied extension files and ignores caches such as `.git`
and `__pycache__`.

## Troubleshooting

- **`Extension source not found`** — pass an existing directory or a URL
  beginning with `https://`, `ssh://`, `git@…` or `file://`.
- **`Already installed: …`** — use `eiga-cli extensions update` or add `--force`
  to `install`.
- **`incompatible API`** — upgrade core or install an extension release whose
  `api` range matches the current core.
- **`No install record`** — the extension was copied by hand; reinstall it with
  a source to make it updatable, or update it manually.
- **`No extensions found`** — the source must contain `eiga-extension.json`,
  either in the directory itself or in child directories.
