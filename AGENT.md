# Agent notes

Source-neutral Python 3.10+ terminal runtime for media discovery/resolution via external extensions. `main.py` → `eiga_cli.app:main`. Base package has no player/torrent dependency; the optional `player` extra adds `eiga_player` + torrent support. Extension API `1.1`; config v2.

## Layout
- `eiga_cli/app.py`, `cli.py` — bootstrap, built-in dispatch (`extensions`, `self`, `explore`), global args.
- `eiga_cli/config.py`, `explore.py`, `media.py`, `player.py`, `ui.py`, `logger.py`, `utils.py`, `version.py` — config, global-search fan-out/merge, media/player handoff, console/log/version helpers.
- `eiga_cli/api/` — public SDK: types, source helpers, fetch/crawl, resolve, prompts, cache, matching, remote, errors.
- `eiga_cli/extensions/` — manifest/loader/registry/context and install/verify/update/remove manager.
- `eiga_cli/self_cmd.py`, `eiga_cli/selfmanage/` — `self info/check-update/update/rollback/uninstall`.
- `tests/` — offline `unittest`; `scripts/` — verify/version/release/bundle checks; `docs/` — docs + hello extension; `task-manager/` — user-owned task tracker.

## Rules
- Core stays source-neutral: no site names/selectors/domains/endpoints in `eiga_cli/`, `config/`, docs, tests, or scripts. `scripts/verify.py` enforces this and keeps SDK selector defaults neutral (`link` = `a[href]` only).
- Never import legacy `src.*`; use `eiga_cli` / `eiga_cli.api`.
- Extensions return `MediaRequest`; core owns play/download/player handoff.
- Test scraping changes in the extension repo/lab first; never add site logic to core.
- Keep config v2; source settings belong in extensions or `extensions.<id>`.
- Update docs/tests when behavior changes. Don't overwrite unrelated uncommitted files.
- Commit immediately after every change with a short descriptive message.
- Version bumps via `scripts/bump_version.py --set`; `--check` must pass. Don't rewrite published tags.
- `task-manager/` has its own `SKILL.md` workflow; touch it only when asked.

## Verify
```bash
.venv/bin/python scripts/verify.py --skip-bundle
.venv/bin/python -m unittest discover -s tests -v
.venv/bin/python scripts/bump_version.py --check
.venv/bin/python main.py --version
.venv/bin/python main.py --list-extensions
```
