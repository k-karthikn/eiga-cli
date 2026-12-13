"""Offline archive guard for the merged eiga-cli/eiga-player release binaries.

Usage:
    python scripts/check_bundle.py dist/eiga-cli linux-x86_64
    python scripts/check_bundle.py dist/eiga-cli linux-x86_64 --require-torrent

The target selects the platform-specific TLS checks. PyInstaller must be
installed; no network access and no target execution is performed here.

The player no longer embeds a webview: embed pages use the system browser, so
there is no GTK/WebKitGTK runtime to require.
"""

from __future__ import annotations

import sys
from pathlib import Path

from PyInstaller.archive.readers import CArchiveReader


PLAYER_MODULES = (
    "eiga_player",
    "eiga_player.backends",
    "eiga_player.browser",
    "eiga_player.browser_page",
    "eiga_player.choose",
    "eiga_player.cli",
    "eiga_player.config",
    "eiga_player.detach",
    "eiga_player.main",
    "eiga_player.models",
    "eiga_player.players",
    "eiga_player.preflight",
    "eiga_player.router",
)

TORRENT_MODULES = (
    "eiga_player.torrent",
    "eiga_player.torrent.config",
    "eiga_player.torrent.errors",
    "eiga_player.torrent.reader",
    "eiga_player.torrent.selection",
    "eiga_player.torrent.server",
    "eiga_player.torrent.session",
    "eiga_player.torrent.stream",
)

TARGETS = frozenset({
    "linux-x86_64",
    "linux-aarch64",
    "windows-x86_64",
})


def require_prefix(names: set[str], prefix: str, label: str) -> None:
    if not any(name.startswith(prefix) for name in names):
        raise SystemExit(f"Missing bundled {label}: {prefix}*")


def main(argv: list[str]) -> int:
    args = list(argv[1:])
    require_torrent = "--require-torrent" in args
    args = [arg for arg in args if arg != "--require-torrent"]
    if len(args) != 2:
        raise SystemExit(
            "Usage: check_bundle.py ARCHIVE TARGET [--require-torrent]"
        )
    path, target = args
    if target not in TARGETS:
        raise SystemExit(f"Unknown target {target!r}; expected one of {sorted(TARGETS)}")
    if not Path(path).is_file():
        raise SystemExit(f"Archive does not exist: {path}")

    archive = CArchiveReader(path)
    names = set(archive.toc)

    if not any(name.endswith("hls.min.js") for name in names):
        raise SystemExit("Missing installed eiga_player/assets/hls.min.js")

    pyz = archive.open_embedded_archive("PYZ.pyz")
    missing_modules = [name for name in PLAYER_MODULES if name not in pyz.toc]
    if missing_modules:
        raise SystemExit(f"Missing installed player modules: {', '.join(missing_modules)}")

    # Torrent/magnet support is optional. When requested, require the bundled engine.
    missing_torrent = [name for name in TORRENT_MODULES if name not in pyz.toc]
    has_libtorrent = any(name.startswith("libtorrent/") for name in names)
    if require_torrent:
        if missing_torrent:
            raise SystemExit(f"Missing bundled torrent modules: {', '.join(missing_torrent)}")
        require_prefix(names, "libtorrent/", "libtorrent engine")
    else:
        if missing_torrent or not has_libtorrent:
            print("note: torrent/libtorrent support not bundled (optional)")

    # A Python that statically links OpenSSL exposes ``_ssl`` as a built-in
    # module (the uv standalone builds do this), so no libssl/libcrypto shared
    # object travels in the archive. Only require the shared libraries when
    # ``_ssl`` is a separate extension module that links against them.
    bundled_ssl = any(Path(name).name.startswith("_ssl") for name in names)

    if target == "windows-x86_64":
        if bundled_ssl:
            require_prefix(names, "libssl-3", "OpenSSL library")
            require_prefix(names, "libcrypto-3", "OpenSSL library")
        python_dlls = [name for name in names
                       if name.lower().startswith("python3") and name.lower().endswith(".dll")]
        if not python_dlls:
            raise SystemExit("Missing bundled Python DLL")
        for dll in python_dlls:
            if b"UPX!" in archive.extract(dll)[:4096]:
                raise SystemExit(f"{dll} is UPX-compressed; Wine cannot load it")
    elif bundled_ssl:
        require_prefix(names, "libssl.so", "OpenSSL library")
        require_prefix(names, "libcrypto.so", "OpenSSL library")

    torrent_status = "with torrent support" if (not missing_torrent and has_libtorrent) else "without torrent support"
    print(f"{path}: player asset, modules and {target} TLS checks OK ({torrent_status}, "
          f"{len(names)} archive entries)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
