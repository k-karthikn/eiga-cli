# -*- mode: python ; coding: utf-8 -*-
"""One-file build for eiga-cli plus the pinned PyPI eiga-player package.

Based on eiga-player.spec: one Python runtime, one executable, no companion
player binary. There is no embedded webview — embed pages open in the user's
system browser — so no pywebview/GTK/WebKitGTK runtime is collected.
"""

import re
import subprocess
import sys
from importlib.resources import files
from pathlib import Path

from PyInstaller.utils.hooks import collect_all


root = Path(SPECPATH)
is_windows = sys.platform.startswith('win')

excludes = [
    'tkinter', 'unittest', 'test', 'tests', 'pydoc',
    'webview', 'gi', 'PyQt5', 'PyQt6', 'PySide2', 'PySide6',
]

# The player's modules are imported dynamically in places, so list them all.
# eiga_player.__main__ is intentionally omitted: importing it raises SystemExit.
player_modules = [
    'eiga_player',
    'eiga_player.backends',
    'eiga_player.browser',
    'eiga_player.browser_page',
    'eiga_player.choose',
    'eiga_player.cli',
    'eiga_player.config',
    'eiga_player.detach',
    'eiga_player.main',
    'eiga_player.models',
    'eiga_player.players',
    'eiga_player.preflight',
    'eiga_player.router',
]
torrent_modules = [
    'eiga_player.torrent',
    'eiga_player.torrent.config',
    'eiga_player.torrent.errors',
    'eiga_player.torrent.reader',
    'eiga_player.torrent.selection',
    'eiga_player.torrent.server',
    'eiga_player.torrent.session',
    'eiga_player.torrent.stream',
]
player_asset = files("eiga_player").joinpath("assets/hls.min.js")

# Torrent/magnet support is optional. Collect libtorrent when available, but do
# not fail the build when it is intentionally not installed.
try:
    libtorrent_datas, libtorrent_binaries, libtorrent_hidden = collect_all('libtorrent')
except Exception:
    libtorrent_datas, libtorrent_binaries, libtorrent_hidden = [], [], []
has_libtorrent = bool(libtorrent_datas or libtorrent_binaries or libtorrent_hidden)
if has_libtorrent:
    player_modules = player_modules + torrent_modules
    print("[eiga-cli.spec] torrent support enabled (libtorrent bundled)")
else:
    print("[eiga-cli.spec] torrent support not bundled (libtorrent not available)")

hiddenimports = player_modules + libtorrent_hidden

a = Analysis(
    ['main.py'],
    pathex=[str(root)],
    binaries=libtorrent_binaries,
    datas=[(str(player_asset), 'eiga_player/assets')] + libtorrent_datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=excludes,
    noarchive=False,
    optimize=0,
)

if not is_windows:
    # Keep only the OpenSSL libraries this Python actually links against.
    needed_ssl_libs = set()
    for dest, src, _ in a.binaries:
        if not Path(str(dest)).name.startswith('_ssl'):
            continue
        try:
            output = subprocess.check_output(
                ['ldd', str(src)], text=True, stderr=subprocess.DEVNULL)
        except (OSError, subprocess.SubprocessError):
            continue
        for line in output.splitlines():
            match = re.match(r'\s*(\S+)\s*=>', line)
            if match:
                lib = Path(match.group(1)).name
                if lib.startswith(('libssl.so', 'libcrypto.so')):
                    needed_ssl_libs.add(lib)
    if not needed_ssl_libs:
        needed_ssl_libs = {
            'libssl.so.3', 'libcrypto.so.3', 'libssl.so.4', 'libcrypto.so.4',
        }

    # Icon themes, locales and similar host data are not needed by a console
    # program; shipping them again duplicates several MB in the binary.
    def keep_data(item):
        dest = str(item[0]).replace('\\', '/')
        if dest.startswith(('share/icons/', 'share/themes/', 'share/locale/')):
            return False
        return True

    def keep_binary(item):
        dest, src, _ = item
        name = str(dest)
        source = str(src).replace('\\', '/')
        if name.startswith('libpython'):
            return True
        # Python's _ssl extension and yt-dlp need these at runtime.
        if name.startswith(('libssl.so', 'libcrypto.so')):
            return name in needed_ssl_libs
        if '/site-packages/' in source or 'lib-dynload' in source or '/lib/python3.' in source:
            return keep_data((name, src, None))
        return False

    a.binaries = [item for item in a.binaries if keep_binary(item)]
    a.datas = [item for item in a.datas if keep_data(item)]

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name='eiga-cli',
    debug=False,
    bootloader_ignore_signals=False,
    strip=not is_windows,
    # UPX-compressing the Python DLL makes Wine fail to initialize it.
    upx=not is_windows,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=True,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
