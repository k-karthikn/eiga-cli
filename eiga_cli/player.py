"""Bridge from eiga-cli's resolved link to the installed eiga-player."""

from __future__ import annotations

from .ui import console, detail, error, warn
from .utils import safe_header_items
from .version import EMBEDDED_PLAYER_VERSION

_PLAYER_IMPORT_ERROR: Exception | None = None

try:
    from eiga_player.cli import main as _real_player_main
except Exception as exc:  # optional dependency
    _PLAYER_IMPORT_ERROR = exc

    def _real_player_main(argv: list[str]) -> int:  # type: ignore[no-redef]
        raise RuntimeError("embedded player is not installed")


def player_main(argv: list[str]) -> int:
    """Entry point used for internal player shim modes."""
    if _PLAYER_IMPORT_ERROR is not None:
        error("Embedded player is not installed.")
        detail("Install the optional player dependency/runtime to use playback.")
        detail(f"Import error: {_PLAYER_IMPORT_ERROR}")
        return 1
    return _real_player_main(argv)


def build_player_argv(url: str, title: str | None = None,
                      headers: dict | None = None, kind: str = "media",
                      fallbacks: tuple[str, ...] = (),
                      player: str | None = None,
                      ask: bool | None = None) -> list[str]:
    argv = [url, "--title", title or "Movie"]
    referer = ""
    cookies = ""
    for key, value in safe_header_items(headers):
        name = key.casefold()
        if name == "referer":
            referer = value
        elif name == "cookie":
            cookies = value
        else:
            argv.extend(["--header", f"{key}: {value}"])
    if referer:
        argv.extend(["--referer", referer])
    if cookies:
        argv.extend(["--cookies", cookies])
    argv.extend(["--kind", kind])
    if player:
        argv.extend(["--player", player])
    if ask is True:
        argv.append("--ask")
    elif ask is False:
        argv.append("--no-ask")
    for fallback in fallbacks:
        argv.extend(["--fallback", fallback])
    return argv


def play(url: str, title: str | None = None, headers: dict | None = None,
         kind: str = "media", fallbacks: tuple[str, ...] = (),
         player: str | None = None, ask: bool | None = None) -> bool:
    if _PLAYER_IMPORT_ERROR is not None:
        error("Playback requires the embedded player runtime, but it is not installed.")
        detail("Install the player-enabled package/build, or use --download / --print-url.")
        detail(f"Import error: {_PLAYER_IMPORT_ERROR}")
        return False
    argv = build_player_argv(url, title, headers, kind, fallbacks, player, ask)
    try:
        status = player_main(argv)
    except Exception as exc:
        error(f"Playback failed: {exc}")
        return False
    if status == 0:
        return True
    if status == 2:
        error("The player rejected the link options or found no usable target.")
    elif status == 130:
        warn("Playback interrupted.")
    else:
        error("No playback path worked. Copy this link into a player:")
        console.print(url, markup=False, soft_wrap=True)
    return False


__all__ = [
    "EMBEDDED_PLAYER_VERSION",
    "build_player_argv",
    "play",
    "player_main",
]
