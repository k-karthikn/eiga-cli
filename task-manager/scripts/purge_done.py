#!/usr/bin/env python3
"""Delete DONE task files and remove their rows from task-manager/INDEX.md.

Usage:
  python3 task-manager/scripts/purge_done.py           # delete DONE tasks + update INDEX.md
  python3 task-manager/scripts/purge_done.py --dry-run # show what would be removed
  python3 task-manager/scripts/purge_done.py --force    # also delete DONE files with local uncommitted changes
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
BASE_DIR = SCRIPT_DIR.parent if SCRIPT_DIR.name == "scripts" else SCRIPT_DIR
INDEX_FILE = BASE_DIR / "INDEX.md"
TASKS_DIR = BASE_DIR / "tasks"

ROW_PATTERN = re.compile(
    r"^\|\s*(?P<status>[A-Z_]+)\s*\|\s*(?P<date>\d{4}-\d{2}-\d{2})\s*\|\s*(?P<desc>[^|]+?)\s*\|\s*\[(?P<label>[^\]]+)\]\((?P<path>[^)]+)\)\s*\|$"
)


def _git_dirty(path: Path) -> bool:
    """Return True when the file has unstaged/staged/untracked changes in git."""
    try:
        root = subprocess.run(
            ["git", "rev-parse", "--show-toplevel"],
            cwd=BASE_DIR,
            check=True,
            capture_output=True,
            text=True,
        ).stdout.strip()
        rel = path.resolve().relative_to(Path(root).resolve())
        proc = subprocess.run(
            ["git", "status", "--porcelain", "--", str(rel)],
            cwd=root,
            check=True,
            capture_output=True,
            text=True,
        )
        return bool(proc.stdout.strip())
    except Exception:
        return False


def parse_index() -> tuple[list[str], list[dict], list[str]]:
    if not INDEX_FILE.exists():
        print(f"ERROR: Missing {INDEX_FILE}")
        sys.exit(1)
    header: list[str] = []
    done: list[dict] = []
    kept: list[str] = []
    for line in INDEX_FILE.read_text(encoding="utf-8").splitlines():
        m = ROW_PATTERN.match(line.strip())
        if not m:
            header.append(line)
            continue
        row = {
            "status": m.group("status").upper(),
            "date": m.group("date"),
            "desc": m.group("desc").strip(),
            "label": m.group("label"),
            "path": m.group("path"),
            "line": line,
        }
        if row["status"] == "DONE":
            done.append(row)
        else:
            kept.append(line)
    return header, done, kept


def main() -> int:
    parser = argparse.ArgumentParser(description="Delete DONE tasks and remove them from INDEX.md")
    parser.add_argument("--dry-run", action="store_true", help="Show what would be removed without changing files")
    parser.add_argument("--force", action="store_true", help="Delete DONE files even if they have local uncommitted git changes")
    args = parser.parse_args()

    header, done_rows, kept_lines = parse_index()
    if not done_rows:
        print("No DONE tasks found in INDEX.md.")
        return 0

    print(f"Found {len(done_rows)} DONE task(s).")
    deleted: list[str] = []
    skipped: list[str] = []
    missing: list[str] = []

    for row in done_rows:
        task_path = (BASE_DIR / row["path"]).resolve()
        exists = task_path.exists()
        dirty = exists and _git_dirty(task_path)
        label = row["label"]

        if dirty and not args.force:
            skipped.append(label)
            print(f"[SKIP DIRTY DELETE] {label} ({row['path']}) has local git changes; kept file, removed from index (use --force to delete file)")
            # do not keep in index; file remains on disk
            continue

        if args.dry_run:
            action = "would delete" if exists else "would remove index row (file missing)"
            print(f"[DRY RUN] {action}: {label}")
            continue

        if exists:
            task_path.unlink()
            deleted.append(label)
            print(f"[DELETED] {label}")
        else:
            missing.append(label)
            print(f"[MISSING FILE] removed index row only: {label}")

    if args.dry_run:
        print("\nDry run only. No files changed.")
        return 0

    # Rebuild index: keep header + non-DONE rows. Dirty DONE files are kept on disk but removed from index.
    out = list(header)
    out.extend(kept_lines)
    # preserve trailing newline
    INDEX_FILE.write_text("\n".join(out).rstrip() + "\n", encoding="utf-8")

    print(
        f"\nDone. deleted={len(deleted)} missing_files={len(missing)} skipped_dirty_delete={len(skipped)} "
        f"remaining_index_rows={len(kept_lines)}"
    )
    if skipped:
        print("Skipped dirty files were left on disk but removed from INDEX.md.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
