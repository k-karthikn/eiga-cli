"""Run the repository's offline checks, plus binary checks when a build exists.

Usage:
    python scripts/verify.py
    python scripts/verify.py --binary dist/eiga-cli --target linux-x86_64

The first three steps match CI. If a built binary is present, the archive guard
and smoke flags are added; pass --skip-bundle to leave those out.
"""

from __future__ import annotations

import argparse
import ast
import platform
import re
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]

# Source/site-specific terms that must not appear in the core runtime/config or
# in default user-facing repo surfaces. This is a guardrail, not legal advice.
# Terms are assembled from fragments so this file does not itself publish the
# legacy source names it screens for.
_LEGACY_SOURCE_PARTS = (
    ("movie", "sda"),
    ("isai", "dub"),
    ("ta", "mil", "rock", "ers"),
    ("en.", "ta", "mil", "rock", "ers", ".bz"),
    ("ta", "mil", "yo", "gi"),
    ("south", "bytes"),
    ("zoko", "anime"),
    ("vid", "src"),
    ("eiga-", "extensions"),
    ("ta", "mil"),
    ("dub", "bed"),
    ("y", "ts"),
)
BANNED_TERMS = re.compile(
    r"\b(?:" + "|".join(re.escape("".join(parts)) for parts in _LEGACY_SOURCE_PARTS) + r")\b",
    re.I,
)

# Files/paths allowed to mention historical source names for audit/migration
# context. Keep this list minimal and explicit.
ALLOW_BANNED_TERMS = {
    Path("SECURITY-AUDIT.md"),
    Path("scripts/verify.py"),
}

# Core code/config must be structurally neutral too.
CORE_SCAN_ROOTS = [Path("eiga_cli"), Path("config/config.json")]
REPO_SCAN_ROOTS = [
    Path("eiga_cli"),
    Path("config"),
    Path("docs"),
    Path("scripts"),
    Path("tests"),
    Path("task-manager"),
    Path("README.md"),
    Path("pyproject.toml"),
    Path("install.sh"),
    Path("install.ps1"),
    Path("eiga-cli.spec"),
    Path("main.py"),
    Path(".github"),
]

# Selector defaults in the core SDK must stay empty/neutral so that site-specific
# scraping lives only in extensions. Keys are field names in
# eiga_cli/api/source.py; values are the only accepted neutral defaults.
NEUTRAL_SELECTOR_DEFAULTS = {
    "downloads": "",
    "entries": "",
    "card": "",
    "title": "",
    "watch_title_pattern": "",
    "link_text": "",
    "link": "a[href]",
}


def detect_target() -> str:
    """Best-effort target name for the host running the verification."""
    if sys.platform.startswith("win"):
        return "windows-x86_64"
    machine = platform.machine().lower()
    if machine in {"aarch64", "arm64"}:
        return "linux-aarch64"
    return "linux-x86_64"


def run_step(label: str, command: list[str], *, capture: bool = False) -> None:
    """Run one check from the repository root, stopping on the first failure."""
    print(f"\n==> {label}")
    try:
        subprocess.run(command, cwd=ROOT, check=True,
                       stdout=subprocess.DEVNULL if capture else None)
    except (OSError, subprocess.CalledProcessError) as exc:
        raise SystemExit(f"{label} failed: {exc}") from exc


def _iter_files(target: Path):
    if target.is_file():
        yield target
        return
    if not target.exists():
        return
    for path in sorted(target.rglob("*")):
        if not path.is_file():
            continue
        if "__pycache__" in path.parts or ".git" in path.parts:
            continue
        yield path


def _scan_paths(paths: list[Path], pattern: re.Pattern[str], *, allow: set[Path] | None = None) -> list[str]:
    bad: list[str] = []
    allow = allow or set()
    for rel in paths:
        target = ROOT / rel
        for path in _iter_files(target):
            rel_path = path.relative_to(ROOT)
            if rel_path in allow:
                continue
            try:
                text = path.read_text(encoding="utf-8")
            except Exception:
                continue
            for i, line in enumerate(text.splitlines(), 1):
                if pattern.search(line):
                    bad.append(f"{rel_path}:{i}:{line.strip()}")
    return bad


def _check_core_structure() -> list[str]:
    issues: list[str] = []
    source = (ROOT / "eiga_cli/api/source.py").read_text(encoding="utf-8")
    # Core selector defaults must remain neutral/empty (extensions own site
    # selectors). Parse each annotated default and assert its literal value.
    for name, expected in NEUTRAL_SELECTOR_DEFAULTS.items():
        match = re.search(
            rf"^[ \t]*{name}[ \t]*:[ \t]*str[ \t]*=[ \t]*(.+?)[ \t]*$",
            source,
            re.MULTILINE,
        )
        if match is None:
            issues.append(f"eiga_cli/api/source.py: missing selector default for {name!r}")
            continue
        raw = match.group(1)
        try:
            value = ast.literal_eval(raw)
        except (SyntaxError, ValueError):
            issues.append(
                f"eiga_cli/api/source.py: cannot parse default for {name!r}: {raw.strip()}"
            )
            continue
        if value != expected:
            issues.append(
                f"eiga_cli/api/source.py: non-neutral default for {name!r}: "
                f"{value!r} (expected {expected!r})"
            )

    config = (ROOT / "config/config.json").read_text(encoding="utf-8")
    legacy_repo = "eiga-" + "extensions"
    if legacy_repo in config.lower():
        issues.append("config/config.json: default config must not point to a source-specific extensions repo")
    return issues


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--binary", help="built binary to check; auto-detected by default")
    parser.add_argument("--target", help="check_bundle target; auto-detected by default")
    parser.add_argument("--skip-bundle", action="store_true",
                        help="run only the offline source checks")
    args = parser.parse_args(argv)

    run_step("unittest", [sys.executable, "-m", "unittest", "discover", "-s", "tests", "-v"])
    run_step("compileall", [sys.executable, "-m", "compileall", "-q",
                            "main.py", "eiga_cli", "scripts"])
    run_step("version check", [sys.executable, "scripts/bump_version.py", "--check"])

    # Core must stay source-neutral.
    print("\n==> core neutrality")
    bad = _scan_paths(CORE_SCAN_ROOTS, BANNED_TERMS)
    bad.extend(_check_core_structure())
    if bad:
        print("\n".join(bad))
        raise SystemExit("Core neutrality check failed: source-specific terms/patterns found in core/config")

    print("\n==> repo neutrality")
    bad = _scan_paths(REPO_SCAN_ROOTS, BANNED_TERMS, allow=ALLOW_BANNED_TERMS)
    if bad:
        print("\n".join(bad))
        raise SystemExit("Repo neutrality check failed: source-specific terms found outside allowed audit files")

    # The legacy `src.*` package was removed in 0.8.0. Core must still import
    # `eiga_cli` directly so stale legacy imports cannot creep back in.
    print("\n==> core import boundary")
    import_pat = re.compile(r"^\s*(?:from|import)\s+src(?:\.|\s|$)")
    boundary_bad = []
    targets = [ROOT / "main.py", *sorted((ROOT / "eiga_cli").rglob("*.py"))]
    for target in targets:
        text = target.read_text(encoding="utf-8")
        for line_number, line in enumerate(text.splitlines(), 1):
            if import_pat.match(line):
                boundary_bad.append(
                    f"{target.relative_to(ROOT)}:{line_number}:{line}")
    if boundary_bad:
        print("\n".join(boundary_bad))
        raise SystemExit("Core import boundary failed: stale legacy src.* import")

    if args.skip_bundle:
        return 0

    binary = Path(args.binary) if args.binary else None
    if binary is None:
        candidates = [ROOT / "dist" / "eiga-cli", ROOT / "dist" / "eiga-cli.exe"]
        binary = next((path for path in candidates if path.is_file()), None)
    if binary is None:
        print("\nNo built binary found in dist/; skipping archive and smoke checks.")
        return 0
    if not binary.is_file():
        raise SystemExit(f"Binary does not exist: {binary}")

    target = args.target or detect_target()
    run_step("archive guard", [sys.executable, "scripts/check_bundle.py",
                               str(binary), target])
    for flags in (["--help"], ["--player-version"], ["--_yt-dlp", "--version"]):
        run_step(f"smoke {' '.join(flags)}", [str(binary), *flags], capture=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
