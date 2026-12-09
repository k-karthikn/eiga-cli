# Verification

## Offline checks (core)

```bash
.venv/bin/python scripts/verify.py --skip-bundle
```

This runs:
- `unittest` discovery (`tests/`)
- `compileall` for `main.py`, `eiga_cli/`, `scripts/`
- `scripts/bump_version.py --check`
- core neutrality check (no site-specific terms in `eiga_cli/` or `config/config.json`)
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
.venv/bin/python main.py --list-extensions
.venv/bin/python main.py --help
.venv/bin/python main.py extensions --help
```

Installer smoke (writes only to the given temp dir):

```bash
tmp="$(mktemp -d)"
.venv/bin/python main.py extensions install /path/to/extensions-root --extensions-dir "$tmp"
.venv/bin/python main.py extensions list --extensions-dir "$tmp"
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
