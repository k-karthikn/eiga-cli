# Verification

## Offline checks (core)

```bash
.venv/bin/python scripts/verify.py --skip-bundle
```

This runs:
- `unittest` discovery (`tests/`)
- `compileall` for `main.py`, `eiga_cli/`, `scripts/`
- `scripts/bump_version.py --check` (pyproject, `version.py`, `config.py`, `PKGBUILD`, `.SRCINFO`, `uv.lock`)
- core neutrality check:
  - no site-specific terms in `eiga_cli/` or `config/config.json`
  - SDK selector defaults in `eiga_cli/api/source.py` are empty/neutral (`link` may only be `a[href]`)
- repo-wide neutrality check across `eiga_cli/`, `config/`, `docs/`, `scripts/`, `tests/`, `task-manager/`, `README.md`, `pyproject.toml`, installers, `eiga-cli.spec`, `main.py`, and `.github/` (only `SECURITY-AUDIT.md` and `scripts/verify.py` may mention historical source names)
- core import boundary check (no stale legacy `from src.*` / `import src.*` in `eiga_cli/` or `main.py`)

## Direct commands

```bash
# Optional: include embedded player runtime so player-bridge tests run
# uv sync --extra player

.venv/bin/python -m unittest discover -s tests -v
.venv/bin/python -m compileall -q main.py eiga_cli scripts
.venv/bin/python scripts/bump_version.py --check
```

## Extension checks

Core runtime smoke:

```bash
.venv/bin/python main.py --version
.venv/bin/python main.py --list-extensions
.venv/bin/python main.py --help
.venv/bin/python main.py self info
.venv/bin/python main.py explore --help
.venv/bin/python main.py extensions --help
```

Installer smoke (writes only to the given temp dir):

```bash
tmp="$(mktemp -d)"
.venv/bin/python main.py extensions install /path/to/extensions-root --extensions-dir "$tmp"
.venv/bin/python main.py extensions list --extensions-dir "$tmp"
.venv/bin/python main.py extensions verify --extensions-dir "$tmp"
.venv/bin/python main.py --list-extensions --extensions-dir "$tmp"
.venv/bin/python main.py extensions remove <id> --extensions-dir "$tmp"
rm -rf "$tmp"
```

Extension repo tests (separate repo): run the extension repo's test suite against this core checkout (set `PYTHONPATH` to this repo).

## Build smoke

```bash
uv run pyinstaller --clean --noconfirm eiga-cli.spec
dist/eiga-cli --help
dist/eiga-cli --player-version
dist/eiga-cli --list-extensions
```

Manual/live playback checks are intentionally handled by the maintainer.


## Release asset integrity and authenticity

Release binaries are published with `SHA256SUMS`.

- **Integrity (what install/self-update enforce):** the downloaded file's SHA-256
  matches the `SHA256SUMS` entry published with that release.
- **Authenticity (optional but recommended):** when `SHA256SUMS.minisig` is
  present, verify it with minisign against the project's release public key.

```bash
# Authenticity (when SHA256SUMS.minisig is published)
minisign -Vm SHA256SUMS -p eiga-cli-release.pub

# Integrity (always)
sha256sum --check --ignore-missing SHA256SUMS
```

Notes:
- `v1.0.0` predates this signing/pin-ordering fix. Do **not** rewrite the
  published `v1.0.0` tag. Treat `v1.0.0` as checksum-only and prefer `v1.0.1+`
  for signature-capable verification.
- For `v1.0.1+`, the release workflow pins Linux binary checksums into the
  tagged commit before publishing the tag/release. The source tarball checksum
  is pinned in a follow-up branch commit after the tag exists (the tag archive
  hash depends on the tagged commit content, so it cannot be self-contained in
  that same commit).
- `scripts/verify.py --skip-bundle` confirms source/version/neutrality
  integrity for a checkout; it does not prove GitHub release provenance.
