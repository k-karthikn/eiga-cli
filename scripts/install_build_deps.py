"""Install build dependencies without forcing the optional native webview stack.

The browser-only release targets must not resolve the optional
``player-webview`` extra: it needs cairo/WebKit headers that are absent from
the manylinux and Termux images. Read the requirements from pyproject.toml so
the workflow cannot drift from the pinned player version.
"""

from __future__ import annotations

import os
import subprocess
import sys
from importlib.metadata import requires
from pathlib import Path


def _tomllib():
    """Import TOML support without doing network work at module import time."""
    try:
        import tomllib
        return tomllib
    except ModuleNotFoundError:  # Python 3.10
        subprocess.run([sys.executable, "-m", "pip", "install", "tomli"], check=True)
        import tomli as tomllib  # type: ignore[no-redef]
        return tomllib


def main(root: Path | None = None) -> int:
    root = root or Path.cwd()
    tomllib = _tomllib()
    project = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    base_deps = project["dependencies"]
    player_deps = (project.get("optional-dependencies") or {}).get("player", [])
    player_pkg = [dep for dep in player_deps if dep.startswith("eiga-player")]
    if len(player_pkg) != 1:
        raise SystemExit(f"Expected exactly one eiga-player requirement in [project.optional-dependencies].player, found {len(player_pkg)}")

    python = sys.executable
    termux = bool(os.environ.get("PREFIX")) or Path("/data/data/com.termux").exists()
    include_torrent = os.environ.get("EIGA_BUNDLE_TORRENT", "1") != "0"

    subprocess.run([python, "-m", "pip", "install", *base_deps], check=True)

    if player_deps:
        extra_player = [dep for dep in player_deps if dep not in player_pkg]
        if extra_player:
            subprocess.run([python, "-m", "pip", "install", *extra_player], check=True)
        player_install = [python, "-m", "pip", "install", "--no-deps"]
        if termux:
            # The player package is pure Python; metadata may be stricter than the
            # actual Termux runtime use case when torrent wheels are unavailable.
            player_install.append("--ignore-requires-python")
        subprocess.run(player_install + player_pkg, check=True)

    # Optional torrent engine. Install it on targets with a compatible wheel when
    # torrent-capable bundles are requested.
    if include_torrent and not termux:
        torrent = [req for req in (requires("eiga-player") or [])
                   if req.lower().startswith("libtorrent")]
        if torrent:
            subprocess.run([python, "-m", "pip", "install", *torrent], check=True)

    project_install = [python, "-m", "pip", "install", "--no-deps"]
    if termux:
        project_install.append("--ignore-requires-python")
    subprocess.run(project_install + ["."], check=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
