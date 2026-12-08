# Task: Fix v0.8.3 release workflow failure (linux webview build)

- **Status:** DONE
- **Created:** 2026-12-06
- **Priority:** P0 (release blocked)

## Objective
Unblock the `v0.8.3` GitHub release by fixing the Linux binary build failure in
`.github/workflows/release.yml`, then publish a clean release with working
linux-x86_64 native webview support.

## Context / what happened (2026-12-06)

### Commits pushed (main)
- `c259286` `fix(build): require native webview in linux x86_64 release builds`
- `f6e5c86` `feat(cli): add shared UI and print-url runtime flow`
- `169f53a` `refactor(self): use shared UI for self command output`
- `8b07128` `fix(self-update): skip no-op updates and add coverage`
- `6fb18e1` `fix(packaging): harden local build-from-source webview checks`
- `a802af5` `fix(core): harden remote JSON caching and URL/header validation`
- `fdffad9` `fix(extensions): harden installer input handling and copying`
- `e448807` `docs: document print-url flow and self-update/build behavior`
- `4ebec43` `fix(ci): install available webkit2gtk dev package for linux release` (CI fix attempt)
- `8777eea` `fix(ci): avoid shell quoting issue in release build step` (CI fix attempt)

CI push run for `e448807` passed (`47632399635`).

### Release attempts (Release workflow, main)

1. **Run 47632477205** (`workflow_dispatch`, no release_tag) — FAILED
   - `Resolve version and tag` bumped version to `0.8.3`, committed
     `9c410ce chore(release): v0.8.3 [skip ci]`, created tag `v0.8.3` -> `9c410ce`.
   - `Build linux-x86_64` failed in "Build Linux binary (manylinux 2.28)".
   - Root cause: manylinux_2_28 (AlmaLinux 8 based) image does not provide
     `webkit2gtk4.1-devel` / `webkit2gtk4.0-devel` package names used by the
     workflow; `yum install webkit2gtk4.1-devel || yum install webkit2gtk4.0-devel`
     exited non-zero under `set -e`.
   - `Build windows-x86_64` and `Build linux-aarch64` succeeded; publish was skipped.

2. **Run 47632859151** (`workflow_dispatch`, release_tag=v0.8.3) — FAILED (early)
   - After pushing `4ebec43` (workflow fix), reran with `release_tag=v0.8.3`.
   - Failed in `Resolve version and tag` because tag `v0.8.3` still pointed to
     `9c410ce` but workflow HEAD/expected commit was `4ebec43`.
   - This exposed a resume-flow footgun: moving the release tag manually is
     required when the workflow fix lands after the bump commit.

3. **Run 47632959146** (`workflow_dispatch`, release_tag=v0.8.3, release_commit=8777eea) — FAILED
   - Version/tag resolution passed after moving tag to `8777eea`.
   - `Build windows-x86_64` ✅ and `Build linux-aarch64` ✅ succeeded.
   - `Build linux-x86_64` ❌ failed during `pip install ".[player-webview]"`.
   - WebKit deps installed successfully (`webkit2gtk3-devel-2.54.3-1.el8_10` etc., EL8/WebKitGTK 4.0 API).
   - Failure was building PyGObject 3.58.1 (pulled by `PyGObject>=3.50`):
     `Run-time dependency girepository-2.0 found: NO (tried pkg-config and cmake)`.
   - Root cause: PyGObject 3.50+ requires `girepository-2.0` (GLib GIRepository 2.0 API,
     provided by newer glib/gobject-introspection stack). EL8 provides gobject-introspection
     1.56 / girepository-1.0 only, so PyGObject>=3.50 cannot be built on manylinux_2_28.
   - Publish was skipped (no release published).

## Current repo/release state (verify before fixing)
- `origin/main` = `8777eea` (`fix(ci): avoid shell quoting issue in release build step`).
- Local `main` tracks `origin/main`.
- Bump commit exists in history: `9c410ce chore(release): v0.8.3 [skip ci]`.
- Tag `v0.8.3` currently points to `8777eea` (force-updated during recovery; contains 0.8.3 version bump).
- `v0.8.3` GitHub release is **not** published.
- Latest release workflow run: `47633351116` (failed).
- Untracked local files (do not commit): `mpv-shot0001.jpg`, `task-manager/tasks/025-029*.md`.

## Root-cause analysis

### A. PyGObject/girepository version mismatch on manylinux_2_28 (primary blocker now)
- linux-x86_64 release build uses `ghcr.io/yt-dlp/manylinux_2_28_x86_64-shared` (EL8 userspace).
- Workflow now installs `webkit2gtk3-devel` successfully (correct EL8 package; WebKitGTK 4.0).
- `pyproject.toml` extra: `player-webview = ["PyGObject>=3.50; sys_platform == 'linux'"]`.
- PyGObject 3.50+ moved to `girepository-2.0` (GIRepository 2.0). EL8 only has girepository-1.0.
- Therefore `pip install ".[player-webview]"` fails at metadata/build time on EL8.

This is a real compatibility constraint, not a missing-package name typo.

### B. Build-environment choice conflicts with project dependency constraint
- The project requires native webview on linux-x86_64 release builds (bundle guard enforced).
- The chosen manylinux_2_28 image is good for broad Linux binary compatibility but its GI stack is too old for PyGObject>=3.50.
- Need a deliberate choice: older PyGObject compatible with EL8, or different build strategy/image.

### C. Resume/tag recovery is fragile (secondary)
- Workflow tag verification requires existing tag to point at checked-out HEAD commit.
- Failed post-tag builds + follow-up workflow-fix commits create tag-mismatch failures.
- Force-moving tags works but is error-prone and leaves confusing history.

### D. Workflow shell/YAML quoting hazard (process)
- Shell is embedded in YAML run blocks; quoting mistakes fail all jobs early.
- The `dnf-command(config-manager)` quoting issue already caused one failed run.

## Fix options (pick one intentionally)

### Option 1 — Make PyGObject constraint/build compatible with EL8 (preferred if safe)
- [ ] Determine latest PyGObject version that builds against girepository-1.0 and works with webkit2gtk3/GTK3.
- [ ] Adjust install strategy for release build only (e.g. preinstall a compatible PyGObject pin before `pip install ".[player-webview]"`) OR relax/adjust extra constraints with care.
- [ ] Ensure runtime/webview code works with that PyGObject version.
- [ ] Keep bundle guard requiring webview backend/typelibs.

### Option 2 — Change linux-x86_64 builder image/strategy
- [ ] Use an image/runner with GIRepository 2.0 + webkit2gtk 4.1 dev packages (newer distro) while preserving acceptable glibc baseline.
- [ ] Re-evaluate manylinux baseline/compatibility and auditwheel implications.
- [ ] Update bundle guard expectations if typelib/library names differ.

### Option 3 — Build linux-x86_64 webview binary on ubuntu-latest (non-manylinux)
- [ ] Fastest path, but changes glibc compatibility baseline and may break older distros.
- [ ] Only acceptable if compatibility tradeoff is explicit.

## What to do next (fresh chat)

1. [ ] Confirm latest run state (`47633351116` failed; no v0.8.3 release published).
2. [ ] Inspect PyGObject version/API constraints vs EL8 packages:
   - `pyproject.toml` (`player-webview` extra)
   - PyGObject release notes / versions supporting girepository-1.0
3. [ ] Choose fix option (prefer Option 1 if compatible).
4. [ ] Implement workflow/spec/pyproject changes minimally.
5. [ ] Validate locally:
   - `python3 -m unittest discover -s tests -v`
   - `python3 scripts/verify.py --skip-bundle`
6. [ ] Decide release version strategy:
   - Prefer a clean new patch bump (e.g. v0.8.4) instead of reusing/moving v0.8.3 tag.
   - If reusing v0.8.3, be explicit about tag/commit and ensure no stale draft/release artifacts.
7. [ ] Push fix, trigger Release workflow, watch to completion.
8. [ ] Verify published assets include linux-x86_64/aarch64/windows + SHA256SUMS and linux-x86_64 passes webview bundle expectations.

## Acceptance criteria
- Release workflow completes green for linux-x86_64, linux-aarch64, windows-x86_64.
- GitHub release is published with expected assets and checksums.
- linux-x86_64 binary includes native webview backend (no silent browser-only fallback regression).
- No fragile manual tag recovery needed for the final successful release.

## Notes / evidence
- Failing run: https://github.com/HaimiyaKurotsuki/eiga-cli/actions/runs/47633351116
- Key error: `Dependency 'girepository-2.0' is required but not found` while building PyGObject 3.58.1 on EL8/manylinux_2_28.
- The original user-visible symptom: installed x86_64 binary opened browser fallback; source run opened native webview. Root packaging issue was missing webview payload; release pipeline still not producing a valid fixed release.

## Verification (2026-12-08)
- The original v0.8.3 linux x86_64 webview build failure was superseded/fixed by later release-workflow changes (`48a0e04`, `6760e4c`, `03caf99`) and subsequent successful releases.
- Current workflow builds linux-x86_64 on Ubuntu 22.04 with WebKit GIR packages and pins `PyGObject==3.50.1` for girepository-1.0 compatibility.
- Tags/releases after v0.8.3 exist (`v0.8.4`..`v0.8.7`), so this specific blocker is no longer open; marked DONE as superseded.
