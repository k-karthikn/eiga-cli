# Manual verification checklist

This checklist covers behavior that cannot be proven by the offline test suite:
GUI playback, external player installation, WebView2/WebKitGTK, magnet/protocol handoff,
TLS inside the player window, and target-specific browser fallback. Run it on a
clean build from `eiga-cli.spec`, record the results, and keep this file updated
when behavior changes.

Source of truth for the automated/build checks:
[verification.md](verification.md).

Use only media/streams you are allowed to access. For repeatable failure-path tests,
prefer a local HTTP server or a small test file over a live third-party site.

## 0. Record the environment

- [ ] Date and tester: `______________________________`
- [ ] OS, architecture and version: `______________________________`
- [ ] Binary artifact path and SHA-256: `______________________________`
- [ ] eiga-cli version from `pyproject.toml` / artifact name: `______________`
- [ ] Python version used to build: `______________________________`
- [ ] VLC version/path: `______________________________`
- [ ] mpv version/path: `______________________________`
- [ ] Native webview available: `WebView2` / `WebKitGTK` / `none`
- [ ] Default browser: `______________________________`
- [ ] Extensions directory used (`--extensions-dir` / config / `EIGA_EXTENSIONS_DIR`): `______________`
- [ ] `eiga-cli --list-extensions` shows the expected extensions

## 1. Fresh build and binary-level checks

Run on the machine that will execute the binary. Replace `<target>` with one of
`linux-x86_64`, `linux-aarch64`, `windows-x86_64`.

- [ ] Build from the spec, not from `main.py`:
      `uv run pyinstaller --clean --noconfirm eiga-cli.spec`
- [ ] Browser-only variant built with `EIGA_PLAYER_WEBVIEW=0` on Linux aarch64;
      full native backend attempted on Linux x86_64 (with
      `uv sync --extra player-webview`) and Windows x86_64.
- [ ] `dist/` contains one executable (`eiga-cli` or `eiga-cli.exe`) and no
      companion player binary.
- [ ] `<binary> --help` exits 0 and lists `--player-version` but no `--mode`.
- [ ] `<binary> --player-version` prints the installed player version.
- [ ] `<binary> --list-extensions` works with the configured extensions dir.
- [ ] `<binary> --_yt-dlp --version` prints the bundled yt-dlp version and does
      **not** show an eiga-cli argparse error.
- [ ] Archive guard passes:
      `python scripts/check_bundle.py <artifact> <target>`.
- [ ] No UPX-compressed `python3*.dll` on Windows (covered by the guard).

## 2. CLI extension smoke checks

These need a configured extension source you are allowed to use and legal test content.

- [ ] `eiga-cli <command> -s <query> --play` reaches the extension, lets you choose a
      result, and hands the final link to the embedded player.
- [ ] `eiga-cli <command> -s <query>` still offers the configured download flow.
- [ ] `eiga-cli -s <query>` global search shows coverage and a merged result list.
- [ ] `--print-url` prints the resolved URL without playing/downloading.

## 3. Native player targets: Linux x86_64 and Windows x86_64

Run with VLC and/or mpv installed. Use a local or authorized test URL.

- [ ] Linux source checkout was prepared with `uv sync --extra player-webview` when native webview is expected.
- [ ] Direct media → VLC starts first and plays audio/video.
- [ ] VLC fails or is unavailable → fallback to mpv works.
- [ ] YouTube URL → mpv path works through bundled yt-dlp shim, with no separate
      `yt-dlp` install required.
- [ ] When VLC and mpv are both unavailable/failing → a WebKitGTK or WebView2
      window opens; no regular browser tab is used.
- [ ] If PyGObject/WebKitGTK is absent, the log reports native player unavailable and uses browser fallback with no noisy traceback.
- [ ] A played link prints playback-started info with PID/log path and returns control while playback continues.
- [ ] Referer/cookie-protected media plays (no 403).
- [ ] HLS test stream plays in the player window.

## 4. Browser-only target: Linux aarch64

- [ ] Binary runs on the target; `--help`, `--player-version` and
      `--_yt-dlp --version` work there.
- [ ] Starting playback sets `EIGA_NO_WEBVIEW=1`; no GTK/WebKitGTK import or
      native player window is attempted.
- [ ] Direct media with VLC/mpv present still uses those external players.
- [ ] With VLC/mpv absent or failing, the default browser opens the loopback
      player page rather than a blank/error page.
- [ ] Exit status is sensible after closing the browser or interrupting.

## 5. Optional magnet/protocol handoff (only when supported by build/runtime)

- [ ] Magnet download opens the OS handler with the raw magnet link (no embedded player).
- [ ] Magnet play uses the supported player/runtime path, or fails with a clear message when unsupported.
- [ ] No `yt-dlp`/`ffmpeg` command is run for magnet links.

## 6. Failure and interruption checks

- [ ] Ctrl+C during playback prints interruption and exits with failure.
- [ ] A resolved link with no working playback path prints a copyable raw URL.
- [ ] A malformed header does not crash the CLI.
- [ ] An extension's remote config outage does not break core startup.

## 7. Core runtime and extension management checks

- [ ] `eiga-cli --help` shows global flags and extension commands (no old provider flags).
- [ ] `eiga-cli --list-extensions` works on a clean setup.
- [ ] `eiga-cli --extension-info <id>` shows manifest and commands.
- [ ] Source-channel `self update` completes and then `--play` still reaches the embedded player (the update re-syncs the `player` extra).
- [ ] A missing/invalid extensions dir shows clear guidance (no crash/traceback).
- [ ] An invalid manifest or API mismatch is reported clearly.
- [ ] `eiga-cli extensions install <path-or-git-url>` into a temp dir works and the installed extension is discoverable.
- [ ] Linux installer puts extensions under `~/.local/share/eiga-cli/extensions`.
- [ ] Windows installer puts extensions under `%LOCALAPPDATA%\eiga-cli\extensions`.

## 8. Sign-off

- [ ] All applicable boxes checked.
- [ ] Failures recorded with OS/arch, artifact SHA-256 and console output.
