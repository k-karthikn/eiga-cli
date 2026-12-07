# Task: Packaging hardening and one-command self update
- **Status:** DONE
- **Created:** 2026-12-06
- **Completed:** 2026-12-06
- **Priority:** P1 (user-facing install/update reliability)

## Objective
Harden packaging/install paths so the x86_64 native-webview regression class
cannot be shipped or locally rebuilt silently, and make `eiga-cli self update`
a single command that checks and skips when already up to date.

## Context (fresh-session)
- Reported runtime bug: installed `eiga-cli redacted-source -s "jjk" --play` fell back to
  browser streaming, while `uv run main.py redacted-source -s "jjk" --play` opened the
  built-in webview window.
- Confirmed root cause: the installed v0.8.2 Linux x86_64 binary release was
  bundled without webview/gi/WebKit payload (`webview_available()` false inside
  the frozen app), so player routed to browser fallback.
- Local commit `c259286` (`fix(build): require native webview in linux x86_64 release builds`)
  fixed the **release pipeline/spec/bundle guard** for future builds:
  - `.github/workflows/release.yml` sets `EIGA_PLAYER_WEBVIEW=1` for linux-x86_64
    and no longer swallows webview dep install failures.
  - `eiga-cli.spec` supports required/disabled/auto webview mode and fails when
    required but not buildable.
  - `scripts/check_bundle.py` rejects linux-x86_64 bundles missing the GTK
    webview backend/typelibs.
- `c259286` is local-only (not pushed/released). Existing broken binary users
  need a patched release, then `eiga-cli self update` (or reinstall).

## A. Packaging / install issues (analysis)

### A1. Local `--build-from-source` can still install a broken x86_64 binary (high)
- `install.sh:357-409` (`install_build_from_source`) runs PyInstaller but never
  sets `EIGA_PLAYER_WEBVIEW=1`; it depends on spec auto-detect.
- Bundle check failure is non-fatal: `uv run python scripts/check_bundle.py "$bin" "$target" || warn "bundle check failed (continuing for local build)"` (`install.sh:380-384`).
- Result: local rebuild/install on linux-x86_64 can silently produce/install a
  browser-only binary (same regression class). Guard is weaker than CI.
- `install.ps1` build-from-source is stricter (throws on bundle-check failure)
  but also does not force `EIGA_PLAYER_WEBVIEW=1`; Windows checks do not enforce
  webview presence.

### A2. `install.sh` source fallback (no `uv`) ignores `--with-webview` (medium)
- `install.sh:329-342` (source install, uv-missing fallback) does
  `python3 -m venv ...` + `pip install "$APP_DIR"` but ignores `--with-webview`.
- This fallback also does not apply Termux libtorrent handling used by the uv
  path (`install.sh:323-328` uses `--no-install-package libtorrent`).

### A3. `--with-webview` semantics/docs are inconsistent (medium)
- `install.sh --help`/docs describe `--with-webview` as source-channel Linux
  native-player extra, but it is also consumed by `--build-from-source` dep sync.
- `docs/installation.md` does not document build-from-source + webview-required
  behavior (`EIGA_PLAYER_WEBVIEW=1`) or the local-build safety caveat.
- Windows build-from-source accepts `-WithWebview` (uv sync extra only); no
  Windows webview bundle enforcement.

### A4. Windows staged binary self-update leaves metadata stale (medium)
- `eiga_cli/selfmanage/updater.py` Windows in-use path stages verified exe and
  returns a helper `.cmd` to swap after exit, but intentionally does not rewrite
  install metadata (`updater.py` ~300-320).
- After helper swaps the binary, `self info` / `check-update` can report stale
  version/tag until metadata is refreshed.

### A5. Webview enforcement scope is narrow (low/known)
- Bundle check enforces webview only for `linux-x86_64` (`scripts/check_bundle.py`).
- Linux aarch64 release is intentionally browser-only (`EIGA_PLAYER_WEBVIEW=0`).
- Windows spec can auto-enable webview when importable, but release/check does
  not require it; macOS is source-only (no binary release workflow).

## B. Self-update UX (analysis)

### Problem
Users must run `eiga-cli self check-update` then `eiga-cli self update`.
`self update` starts updating without first deciding "already up to date".

### Root cause
- `eiga_cli/self_cmd.py` update action always calls `perform_update(...)` and
  prints result; no pre-check/no-op path.
- `eiga_cli/selfmanage/updater.py:perform_update()` always resolves target and
  executes `_binary_update()` or `_source_update()`.
- `_binary_update()` blocks downgrade unless `--force` but has no same-version
  short-circuit; it downloads/verifies/smoke-tests/swaps/rewrites metadata and
  reports `Updated X -> Y` even when target == current.
- `_source_update()` similarly fetches/checks out/syncs/rewrites without a
  same-version no-op short-circuit (except downgrade guard for release tags).
- `check_update()` exists but is only used by `self check-update`.

### Desired behavior
- `eiga-cli self update` is the single command: check latest applicable target,
  update only when needed, otherwise print a clear "already up to date" message
  and exit 0.
- Keep `eiga-cli self check-update` for scriptable inspection/exit-code use.

## Proposed fix plan (confirm before implementing)

### B1. One-command self update (primary)
- [x] In `perform_update()` (or shared helper), compare resolved target to
      installed version/channel state before mutating/installing.
- [x] If already up to date and no `--force`, return a no-op message like
      `eiga-cli is already up to date (X.Y.Z).`
- [x] Keep `--force` as explicit reinstall/reapply path.
- [x] Keep `--dry-run` behavior consistent (`Would update ...` only when update
      is needed; no-op message when not).
- [x] Decide explicit `--ref` semantics for source installs: keep the current
      reapply behavior (documented in help, `--force` not required).
- [x] Update `self_cmd.py` messaging only if needed; keep `check-update` command.
- [x] Update docs/help text to present `self update` as the normal command.

### A1/A2/A3. Packaging hardening
- [x] `install.sh --build-from-source`: for linux-x86_64 native webview builds,
      export `EIGA_PLAYER_WEBVIEW=1` (or fail clearly when unavailable) and make
      bundle-check failure fatal by default (added explicit `--allow-browser-only`).
- [x] `install.ps1 -BuildFromSource`: align webview-required behavior/documentation
      (`EIGA_PLAYER_WEBVIEW=1`, `-AllowBrowserOnly` override).
- [x] `install.sh` uv-missing source fallback: honor `--with-webview` and warn
      about Termux libtorrent handling.
- [x] Update `docs/installation.md`/README install notes for these semantics.

### A4 (optional follow-up)
- [x] Document Windows staged-swap metadata caveat in the updater message and
      `docs/installation.md`.

## Acceptance criteria
- [x] `eiga-cli self update` on an up-to-date managed install makes no network
      download/install changes beyond the check (or clearly performs only the check)
      and exits successfully with "already up to date".
- [x] `eiga-cli self update` still updates when a newer stable release exists.
- [x] `--force` still allows explicit reinstall/reapply.
- [x] `check-update` keeps scriptable behavior.
- [x] Linux x86_64 local build-from-source cannot silently install a webview-missing
      binary without an explicit override.
- [x] Docs match actual installer flags/behavior.

## Verification plan
- [x] Unit tests for updater no-op/same-version/force/dry-run/ref cases.
- [x] Ran the project test suite (`.venv/bin/python -m unittest discover -s tests`,
      125 tests OK; pytest is not a project dependency) plus
      `scripts/verify.py --skip-bundle` and `scripts/bump_version.py --check`.
- [ ] Manual: installed binary up-to-date -> `self update` reports no-op;
      outdated/mock target -> updates. (Not run here; covered by mocked updater tests.)
- [x] Manual script checks: `install.sh --build-from-source --dry-run` shows
      `EIGA_PLAYER_WEBVIEW=1`; `--allow-browser-only` shows `EIGA_PLAYER_WEBVIEW=0`;
      the two flags conflict as expected.
- [ ] Manual: `install.sh --build-from-source` on linux-x86_64 fails when
      webview missing / bundle check fails (unless explicit override). (Not run
      here; the guard is covered by `check_bundle` tests and a dry-run.)

## Completion notes (2026-12-06)
- `perform_update()` now resolves the target first and returns
  `eiga-cli is already up to date (X.Y.Z).` when the resolved stable version
  matches the installed metadata version. `--force` bypasses the shortcut;
  `--dry-run` uses the same no-op path; explicit source `--ref` always reapplies.
- Added `--allow-browser-only` to `check_bundle.py`, `install.sh`, and
  `install.ps1`; bundle-check failures are now fatal for local
  `--build-from-source` installs unless that override is explicit.
- `install.sh` linux-x86_64 build-from-source now exports
  `EIGA_PLAYER_WEBVIEW=1`, installs the `player-webview` extra, and fails the
  bundle guard when the native backend is missing.
- Fixed the stale `linux-x86_64` bundle-guard test fixture (it did not model the
  webview payload added by `c259286`).
- Fixed `_extract_globals` so `eiga-cli self update --version X.Y.Z` reaches the
  subcommand instead of being consumed as the global `--version` flag (same for
  `self check-update --version`/`--tag`). Covered by new parsing/dispatch tests.
- Existing broken v0.8.2 binary users still need a patched release (push
  `c259286` + release) before `self update` can deliver the fix; this task only
  hardens the build/install path and the updater UX.
