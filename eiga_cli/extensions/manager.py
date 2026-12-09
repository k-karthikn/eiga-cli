"""Install, list, update, and remove extensions.

The installer only reads manifests and copies files. It never imports extension
modules, so installing an extension does not execute its code. Normal discovery
and loading happen later when the CLI starts.

Installed sources are recorded in ``<extensions_dir>/.eiga-installed.json`` so
``update``/``remove`` know where an extension came from. The file is optional: a
directory copied in by hand still shows up in ``list`` and ``--list-extensions``.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import re
import shutil
import subprocess
import tempfile
import uuid
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from ..api.errors import ApiMismatchError, EigaError, ExtensionError, ManifestError
from ..ui import console, error, format_status, info, status_style, success, warn
from ..version import API_VERSION
from .loader import api_compatible, discover_extension_dirs
from .manifest import ExtensionManifest, ID_RE

STATE_FILENAME = ".eiga-installed.json"
STATE_SCHEMA_VERSION = 1

_COPY_IGNORE = shutil.ignore_patterns(
    ".git", ".hg", ".svn", "__pycache__", "*.pyc", "*.pyo",
    ".pytest_cache", ".mypy_cache", ".ruff_cache", ".venv", "venv",
    "node_modules", ".DS_Store",
)
_GIT_URL_RE = re.compile(r"^(?:[^@\s]+@[^:\s]+:.+|.+\.git)$")


@dataclass(frozen=True)
class ExtensionRecord:
    id: str
    version: str
    api: str
    path: Path
    source: str = ""
    source_type: str = ""
    ref: str = ""
    commit: str = ""
    checksum: str = ""
    installed_at: str = ""
    status: str = "ok"
    error: str = ""

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["path"] = str(self.path)
        return data


def _now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _tree_sha256(directory: Path) -> str:
    """Deterministic SHA-256 over relative file paths and contents.

    Used to detect post-install tampering with an extension's files. The digest
    is not a signature: it proves the tree matches what was recorded at install
    time, not who authored it.
    """
    hasher = hashlib.sha256()
    for root, dirs, files in os.walk(directory, followlinks=False):
        dirs[:] = sorted(d for d in dirs if d not in {".git", "__pycache__"})
        root_path = Path(root)
        for name in sorted(files):
            path = root_path / name
            if path.is_symlink() or not path.is_file():
                continue
            rel = path.relative_to(directory).as_posix().encode("utf-8")
            hasher.update(rel)
            hasher.update(b"\0")
            with path.open("rb") as handle:
                for chunk in iter(lambda: handle.read(1024 * 1024), b""):
                    hasher.update(chunk)
            hasher.update(b"\0")
    return hasher.hexdigest()


def _git_commit(source_dir: Path) -> str:
    """Resolve the checked-out commit for a git source, or '' if unknown."""
    if not (source_dir / ".git").exists():
        return ""
    try:
        completed = subprocess.run(
            ["git", "-C", str(source_dir), "rev-parse", "HEAD"],
            capture_output=True, text=True, check=False,
        )
    except OSError:
        return ""
    if completed.returncode != 0:
        return ""
    return completed.stdout.strip()


def _state_path(root: Path) -> Path:
    return root / STATE_FILENAME


def _read_state(root: Path) -> dict[str, dict[str, Any]]:
    path = _state_path(root)
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}
    except (OSError, ValueError) as exc:
        raise ExtensionError(f"Invalid install state {path}: {exc}") from exc
    if not isinstance(raw, dict):
        raise ExtensionError(f"Invalid install state {path}: expected an object")
    if raw.get("schema_version") != STATE_SCHEMA_VERSION:
        raise ExtensionError(
            f"Unsupported install state schema_version {raw.get('schema_version')!r} in {path}"
        )
    extensions = raw.get("extensions", {})
    if not isinstance(extensions, dict):
        raise ExtensionError(f"Invalid install state {path}: 'extensions' must be an object")
    return {
        str(key): value for key, value in extensions.items()
        if isinstance(key, str) and isinstance(value, dict)
    }


def _write_state(root: Path, extensions: dict[str, dict[str, Any]]) -> None:
    root.mkdir(parents=True, exist_ok=True)
    payload = {"schema_version": STATE_SCHEMA_VERSION, "extensions": extensions}
    path = _state_path(root)
    temporary = path.with_name(f".{STATE_FILENAME}.tmp-{uuid.uuid4().hex}")
    try:
        temporary.write_text(
            json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )
        os.replace(temporary, path)
    except OSError as exc:
        raise ExtensionError(f"Cannot write install state {path}: {exc}") from exc
    finally:
        temporary.unlink(missing_ok=True)


def _ensure_root(root: Path) -> None:
    try:
        root.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        raise ExtensionError(f"Cannot create extensions directory {root}: {exc}") from exc
    if not root.is_dir():
        raise ExtensionError(f"Extensions path is not a directory: {root}")


def _looks_like_git_url(source: str) -> bool:
    return source.startswith(("http://", "https://", "git://", "ssh://", "file://")) \
        or bool(_GIT_URL_RE.fullmatch(source))


def _prepare_source(source: str, ref: str | None) -> tuple[Path, str, str | None, bool]:
    """Return (source_dir, source_type, recorded_source, is_temporary)."""
    source = source.strip()
    if not source:
        raise ExtensionError("Extension source is required")
    if ref is not None:
        ref = ref.strip()
        if not ref:
            raise ExtensionError("--ref cannot be empty")
        if ref.startswith("-"):
            raise ExtensionError("Invalid --ref value")
    path = Path(source).expanduser()
    if path.exists():
        if ref:
            raise ExtensionError("--ref is only supported for git sources")
        if not path.is_dir():
            raise ExtensionError(f"Extension source is not a directory: {path}")
        return path.resolve(), "local", str(path.resolve()), False
    if not _looks_like_git_url(source):
        raise ExtensionError(
            f"Extension source not found: {source}\n"
            "Pass an existing directory or a git URL (https://..., git@..., file://...)."
        )
    if source.startswith("-"):
        raise ExtensionError("Invalid git source")
    temporary = Path(tempfile.mkdtemp(prefix="eiga-ext-install-"))
    try:
        if ref:
            # SHA-safe path: supports branch/tag names and commit SHAs (when the
            # remote allows fetching by commit). Avoids `git clone --branch`,
            # which rejects commit SHAs.
            commands = [
                ["git", "init", "-q", str(temporary)],
                ["git", "-C", str(temporary), "remote", "add", "origin", source],
                ["git", "-C", str(temporary), "fetch", "--depth", "1", "origin", ref],
                ["git", "-C", str(temporary), "checkout", "-q", "FETCH_HEAD"],
            ]
            for command in commands:
                completed = subprocess.run(command, capture_output=True, text=True, check=False)
                if completed.returncode != 0:
                    detail = (completed.stderr or completed.stdout or "").strip()
                    raise ExtensionError(
                        f"git fetch failed for {source}@{ref}: {detail or 'unknown error'}"
                    )
        else:
            command = ["git", "clone", "--depth", "1", "--", source, str(temporary)]
            completed = subprocess.run(command, capture_output=True, text=True, check=False)
            if completed.returncode != 0:
                detail = (completed.stderr or completed.stdout or "").strip()
                raise ExtensionError(f"git clone failed for {source}: {detail or 'unknown error'}")
    except FileNotFoundError as exc:
        shutil.rmtree(temporary, ignore_errors=True)
        raise ExtensionError("git is required to install from a git URL") from exc
    except Exception:
        shutil.rmtree(temporary, ignore_errors=True)
        raise
    return temporary, "git", source, True


def _candidate_dirs(source_dir: Path) -> list[Path]:
    """Candidate extension directories, allowing SOURCE to be one extension."""
    candidates: list[Path] = []
    if (source_dir / "eiga-extension.json").is_file():
        candidates.append(source_dir)
    candidates.extend(discover_extension_dirs(source_dir))
    seen: set[Path] = set()
    unique: list[Path] = []
    for path in candidates:
        key = path.resolve()
        if key in seen:
            continue
        seen.add(key)
        unique.append(path)
    return unique


def _load_source(source_dir: Path) -> tuple[list[ExtensionManifest], list[str]]:
    manifests: list[ExtensionManifest] = []
    errors: list[str] = []
    seen: dict[str, Path] = {}
    for path in _candidate_dirs(source_dir):
        try:
            manifest = ExtensionManifest.load(path)
        except ManifestError as exc:
            errors.append(str(exc))
            continue
        if manifest.id in seen:
            errors.append(
                f"Duplicate extension id {manifest.id!r} in {seen[manifest.id]} and {path}"
            )
            continue
        seen[manifest.id] = path
        manifests.append(manifest)
    return manifests, errors


def _select_manifests(
    source_dir: Path, ids: list[str] | None
) -> tuple[list[ExtensionManifest], list[str]]:
    manifests, errors = _load_source(source_dir)
    if not ids:
        return manifests, errors
    wanted = set(ids)
    selected = [manifest for manifest in manifests if manifest.id in wanted]
    missing = sorted(wanted - {manifest.id for manifest in selected})
    if missing:
        detail = f"Extension(s) not found in {source_dir}: {', '.join(missing)}"
        if errors:
            detail += "\nInvalid manifests:\n  " + "\n  ".join(errors)
        raise ExtensionError(detail)
    return selected, []


def _validate_api(manifests: list[ExtensionManifest]) -> None:
    incompatible = [
        f"{manifest.id} requires API {manifest.api} (core provides {API_VERSION})"
        for manifest in manifests
        if not api_compatible(manifest.api, API_VERSION)
    ]
    if incompatible:
        raise ApiMismatchError(
            "Cannot install extension(s) with an incompatible API:\n  "
            + "\n  ".join(incompatible)
            + "\nUpgrade eiga-cli or install a compatible extension release."
        )


def _remove_path(path: Path) -> None:
    if path.is_dir() and not path.is_symlink():
        shutil.rmtree(path)
    else:
        path.unlink(missing_ok=True)


def _ignored_names(directory: str, names: list[str]) -> set[str]:
    # shutil.ignore_patterns returns a callable(directory, names) -> set/list.
    ignored = _COPY_IGNORE(directory, names)
    return set(ignored)


def _safe_copytree(source: Path, destination: Path) -> None:
    """Copy extension files without following symlinks or special files."""
    destination.mkdir(parents=True, exist_ok=False)
    for root, dirs, files in os.walk(source, followlinks=False):
        root_path = Path(root)
        rel = root_path.relative_to(source)
        ignored = _ignored_names(root, dirs + files)
        dirs[:] = [d for d in dirs if d not in ignored]
        dst_root = destination / rel
        dst_root.mkdir(parents=True, exist_ok=True)
        for name in dirs:
            src = root_path / name
            if src.is_symlink():
                raise ExtensionError(f"Refusing symlink in extension source: {src}")
        for name in files:
            if name in ignored:
                continue
            src = root_path / name
            dst = dst_root / name
            if src.is_symlink():
                raise ExtensionError(f"Refusing symlink in extension source: {src}")
            if src.is_file():
                shutil.copy2(src, dst)
            # silently skip sockets/fifos/devices


def _copy_extension(source: Path, destination: Path) -> None:
    """Copy into a staging dir, then swap it in to avoid partial installs."""
    staging = destination.with_name(f".{destination.name}.incoming-{uuid.uuid4().hex}")
    backup = destination.with_name(f".{destination.name}.backup-{uuid.uuid4().hex}")
    try:
        _safe_copytree(source, staging)
        if destination.exists():
            destination.rename(backup)
        staging.rename(destination)
    except Exception as exc:
        _remove_path(staging)
        if backup.exists() and not destination.exists():
            backup.rename(destination)
        if isinstance(exc, EigaError):
            raise
        raise ExtensionError(f"Failed to install into {destination}: {exc}") from exc
    else:
        _remove_path(backup)


def _previous_version(destination: Path) -> str:
    try:
        return ExtensionManifest.load(destination).version
    except ManifestError:
        return ""


def _install_manifests(
    root: Path,
    manifests: list[ExtensionManifest],
    *,
    source: str,
    source_type: str,
    ref: str,
    commit: str = "",
    force: bool,
    state: dict[str, dict[str, Any]],
) -> list[ExtensionRecord]:
    _validate_api(manifests)
    conflicts = [
        manifest.id for manifest in manifests if (root / manifest.id).exists() and not force
    ]
    if conflicts:
        raise ExtensionError(
            "Already installed: " + ", ".join(conflicts)
            + "\nUse 'eiga-cli extensions update' or re-run install with --force."
        )

    records: list[ExtensionRecord] = []
    for manifest in manifests:
        destination = root / manifest.id
        previous = _previous_version(destination) if destination.exists() else ""
        assert manifest.path is not None
        _copy_extension(manifest.path, destination)
        checksum = _tree_sha256(destination)
        state[manifest.id] = {
            "version": manifest.version,
            "api": manifest.api,
            "source": source,
            "source_type": source_type,
            "ref": ref,
            "commit": commit,
            "tree_sha256": checksum,
            "installed_at": _now(),
        }
        _write_state(root, state)
        records.append(ExtensionRecord(
            id=manifest.id,
            version=manifest.version,
            api=manifest.api,
            path=destination,
            source=source,
            source_type=source_type,
            ref=ref,
            commit=commit,
            checksum=checksum,
            installed_at=state[manifest.id]["installed_at"],
            status="updated" if previous else "installed",
            error=f"replaced {previous}" if previous and previous != manifest.version else "",
        ))
    return records


def install(
    source: str,
    extensions_dir: Path | str,
    *,
    ids: list[str] | None = None,
    ref: str | None = None,
    force: bool = False,
) -> list[ExtensionRecord]:
    """Install one or more extensions from a local directory or git URL."""
    root = Path(extensions_dir).expanduser()
    _ensure_root(root)
    source_dir, source_type, recorded_source, temporary = _prepare_source(source, ref)
    try:
        manifests, errors = _select_manifests(source_dir, ids)
        if not manifests:
            detail = f"No extensions found in {source_dir} (expected eiga-extension.json)."
            if errors:
                detail += "\nInvalid manifests:\n  " + "\n  ".join(errors)
            raise ExtensionError(detail)
        if errors:
            raise ExtensionError(
                "Cannot install from a source with invalid manifests:\n  "
                + "\n  ".join(errors)
            )
        state = _read_state(root)
        commit = _git_commit(source_dir) if source_type == "git" else ""
        return _install_manifests(
            root, manifests,
            source=recorded_source, source_type=source_type, ref=ref or "",
            commit=commit, force=force, state=state,
        )
    finally:
        if temporary:
            shutil.rmtree(source_dir, ignore_errors=True)


def _scan_definitions(
    root: Path,
) -> tuple[dict[str, ExtensionManifest], dict[str, tuple[Path, str]]]:
    manifests: dict[str, ExtensionManifest] = {}
    invalid: dict[str, tuple[Path, str]] = {}
    for path in discover_extension_dirs(root):
        try:
            manifest = ExtensionManifest.load(path)
        except ManifestError as exc:
            invalid[path.name] = (path, str(exc))
            continue
        manifests[manifest.id] = manifest
    return manifests, invalid


def _tamper_error(info: dict[str, Any], directory: Path) -> str:
    """Return a message when installed files no longer match their checksum."""
    recorded = str(info.get("tree_sha256", ""))
    if not recorded or not directory.is_dir():
        return ""
    if _tree_sha256(directory) != recorded:
        return "installed files differ from the checksum recorded at install time"
    return ""


def list_extensions(extensions_dir: Path | str) -> list[ExtensionRecord]:
    """Return installed/discovered extensions without importing their code."""
    root = Path(extensions_dir).expanduser()
    state = _read_state(root) if root.exists() else {}
    manifests, invalid = _scan_definitions(root) if root.exists() else ({}, {})
    identifiers = sorted(set(state) | set(manifests) | set(invalid))
    records: list[ExtensionRecord] = []
    for identifier in identifiers:
        info = state.get(identifier, {})
        manifest = manifests.get(identifier)
        if manifest is not None:
            path = manifest.path or root / identifier
            status = "ok" if api_compatible(manifest.api, API_VERSION) else "api-mismatch"
            error = "" if status == "ok" else (
                f"requires API {manifest.api} (core provides {API_VERSION})"
            )
            if status == "ok":
                tampered = _tamper_error(info, path)
                if tampered:
                    status, error = "modified", tampered
            records.append(ExtensionRecord(
                id=manifest.id, version=manifest.version, api=manifest.api,
                path=path,
                source=str(info.get("source", "")),
                source_type=str(info.get("source_type", "manual")),
                ref=str(info.get("ref", "")),
                commit=str(info.get("commit", "")),
                checksum=str(info.get("tree_sha256", "")),
                installed_at=str(info.get("installed_at", "")),
                status=status, error=error,
            ))
            continue
        if identifier in invalid:
            path, error = invalid[identifier]
            records.append(ExtensionRecord(
                id=identifier, version=str(info.get("version", "?")),
                api=str(info.get("api", "?")), path=path,
                source=str(info.get("source", "")),
                source_type=str(info.get("source_type", "manual")),
                ref=str(info.get("ref", "")),
                commit=str(info.get("commit", "")),
                checksum=str(info.get("tree_sha256", "")),
                installed_at=str(info.get("installed_at", "")),
                status="invalid", error=error,
            ))
            continue
        path = root / identifier
        records.append(ExtensionRecord(
            id=identifier, version=str(info.get("version", "?")),
            api=str(info.get("api", "?")), path=path,
            source=str(info.get("source", "")),
            source_type=str(info.get("source_type", "")),
            ref=str(info.get("ref", "")),
            commit=str(info.get("commit", "")),
            checksum=str(info.get("tree_sha256", "")),
            installed_at=str(info.get("installed_at", "")),
            status="missing", error="installed record exists but the directory is gone",
        ))
    return records


def _find_manifest(source_dir: Path, extension_id: str) -> ExtensionManifest:
    for manifest in _load_source(source_dir)[0]:
        if manifest.id == extension_id:
            return manifest
    raise ExtensionError(f"Extension {extension_id!r} not found in {source_dir}")


def update(
    extensions_dir: Path | str,
    extension_id: str | None = None,
    *,
    all: bool = False,
) -> list[ExtensionRecord]:
    """Reinstall one (or every) recorded extension from its original source."""
    if bool(extension_id) == bool(all):
        raise ExtensionError("Choose one extension id or pass --all")
    root = Path(extensions_dir).expanduser()
    state = _read_state(root)
    if not state:
        raise ExtensionError("No installed extensions have a recorded source to update.")
    if all:
        identifiers = list(state)
    else:
        assert extension_id is not None
        if extension_id not in state:
            raise ExtensionError(
                f"No install record for {extension_id!r}. Reinstall it with "
                "'eiga-cli extensions install' first."
            )
        identifiers = [extension_id]

    missing_source = [
        identifier for identifier in identifiers
        if not str(state[identifier].get("source", "")).strip()
    ]
    if missing_source:
        raise ExtensionError(
            "No source recorded for: " + ", ".join(missing_source)
            + "\nReinstall those extensions with 'eiga-cli extensions install'."
        )

    groups: dict[tuple[str, str, str], list[str]] = {}
    for identifier in identifiers:
        info = state[identifier]
        key = (
            str(info.get("source", "")),
            str(info.get("source_type", "")),
            str(info.get("ref", "")),
        )
        groups.setdefault(key, []).append(identifier)

    records: list[ExtensionRecord] = []
    for (source, _source_type, ref), group_ids in groups.items():
        source_dir, resolved_type, recorded_source, temporary = _prepare_source(
            source, ref or None
        )
        try:
            selected = [_find_manifest(source_dir, identifier) for identifier in group_ids]
            commit = _git_commit(source_dir) if resolved_type == "git" else ""
            records.extend(_install_manifests(
                root, selected,
                source=recorded_source, source_type=resolved_type, ref=ref,
                commit=commit, force=True, state=state,
            ))
        finally:
            if temporary:
                shutil.rmtree(source_dir, ignore_errors=True)
    return records


def remove(
    extensions_dir: Path | str,
    extension_id: str,
    *,
    force: bool = False,
) -> str:
    """Remove an extension directory and its install record."""
    if not ID_RE.fullmatch(extension_id):
        raise ExtensionError(f"Invalid extension id {extension_id!r}")
    root = Path(extensions_dir).expanduser()
    destination = root / extension_id
    state = _read_state(root) if root.exists() else {}

    if not destination.exists():
        if extension_id in state and force:
            state.pop(extension_id, None)
            _write_state(root, state)
            return extension_id
        if extension_id in state:
            raise ExtensionError(
                f"{extension_id!r} has a stale install record but no directory; "
                "pass --force to drop the record."
            )
        raise ExtensionError(f"Extension {extension_id!r} is not installed in {root}")

    valid_directory = False
    try:
        valid_directory = ExtensionManifest.load(destination).id == extension_id
    except ManifestError:
        pass
    if not valid_directory and not force:
        raise ExtensionError(
            f"{destination} does not contain a valid {extension_id!r} extension; "
            "pass --force to remove it anyway."
        )

    _remove_path(destination)
    if extension_id in state:
        state.pop(extension_id, None)
        _write_state(root, state)
    return extension_id


def _source_label(record: ExtensionRecord) -> str:
    if not record.source:
        return "-"
    if record.source_type == "git" and record.ref:
        return f"{record.source} ({record.ref})"
    return record.source


def _load_config_json(path: Path) -> dict[str, Any]:
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}
    except (OSError, ValueError) as exc:
        raise ExtensionError(f"Invalid config {path}: {exc}") from exc
    if not isinstance(raw, dict):
        raise ExtensionError(f"Invalid config {path}: expected a JSON object")
    return raw


def _write_config_json(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.tmp-{uuid.uuid4().hex}")
    try:
        temporary.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        os.replace(temporary, path)
    except OSError as exc:
        raise ExtensionError(f"Cannot write config {path}: {exc}") from exc
    finally:
        temporary.unlink(missing_ok=True)



def _confirm_trust(source: str, *, assume_yes: bool) -> bool:
    if assume_yes or os.environ.get("EIGA_TRUST_EXTENSIONS") == "1":
        return True
    if not sys.stdin.isatty():
        error("Refusing to install untrusted extension code in non-interactive mode.")
        info("Re-run with --yes (or set EIGA_TRUST_EXTENSIONS=1) only if you trust this source.")
        return False
    warn("Extensions execute Python code when loaded. Install only sources you trust.")
    info(f"Source: {source}")
    try:
        answer = input("Continue? [y/N]: ").strip().lower()
    except EOFError:
        return False
    return answer in {"y", "yes"}
def cli_main(argv: list[str], extensions_dir: Path | str, config_path: Path | str | None = None) -> int:
    """Run the built-in ``eiga-cli extensions`` command."""
    parser = argparse.ArgumentParser(
        prog="eiga-cli extensions",
        description="Install, list, update, or remove extensions.",
    )
    sub = parser.add_subparsers(dest="action", required=True, metavar="ACTION")

    list_parser = sub.add_parser("list", help="List installed extensions")
    list_parser.add_argument("--json", action="store_true", help="Print machine-readable JSON")

    verify_parser = sub.add_parser(
        "verify", help="Check installed files against the checksum recorded at install time"
    )
    verify_parser.add_argument("--json", action="store_true", help="Print machine-readable JSON")

    install_parser = sub.add_parser("install", help="Install from a directory or git URL")
    install_parser.add_argument("source", metavar="SOURCE", help="Local directory or git URL")
    install_parser.add_argument("--id", dest="ids", action="append", metavar="ID",
                                help="Install only this extension id (repeatable)")
    install_parser.add_argument("--ref", metavar="REF", help="Git branch, tag, or commit to install")
    install_parser.add_argument("--force", action="store_true",
                                help="Replace extensions that are already installed")
    install_parser.add_argument("--yes", action="store_true",
                                help="Acknowledge trust prompt for untrusted extension code (required in non-interactive mode)")

    update_parser = sub.add_parser("update", help="Reinstall from the recorded source")
    update_parser.add_argument("id", nargs="?", metavar="ID", help="Extension id to update")
    update_parser.add_argument("--all", action="store_true", help="Update every recorded extension")
    update_parser.add_argument("--yes", action="store_true",
                               help="Acknowledge trust prompt for untrusted extension code (required in non-interactive mode)")

    remove_parser = sub.add_parser("remove", help="Remove an installed extension")
    remove_parser.add_argument("id", metavar="ID", help="Extension id to remove")
    remove_parser.add_argument("--force", action="store_true",
                               help="Remove even if the directory has no matching manifest")

    sub.add_parser("dir", help="Show the resolved extensions directory")

    set_dir_parser = sub.add_parser("set-dir", help="Save the default extensions directory in config (replaces all)")
    set_dir_parser.add_argument("path", nargs="?", metavar="PATH", help="Extensions directory path")
    set_dir_parser.add_argument("--clear", action="store_true", help="Remove saved extensions_dir(s) from config")

    sub.add_parser("dirs", help="Show configured extension directories")

    add_dir_parser = sub.add_parser("add-dir", help="Add an extensions directory (kept in order; first match wins)")
    add_dir_parser.add_argument("path", metavar="PATH", help="Extensions directory path to add")

    remove_dir_parser = sub.add_parser("remove-dir", help="Remove an extensions directory from config")
    remove_dir_parser.add_argument("path", metavar="PATH", help="Extensions directory path to remove")

    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:
        return int(exc.code) if isinstance(exc.code, int) else 2

    root = Path(extensions_dir).expanduser()
    try:
        if args.action == "list":
            records = list_extensions(root)
            if args.json:
                print(json.dumps([record.to_dict() for record in records], indent=2))
                return 0
            info(f"Extension directory: {root}")
            if not records:
                warn("No extensions installed.")
                info("Install one with: eiga-cli extensions install <path-or-git-url>")
                return 0
            console.print("")
            console.print(f"[header]{'ID':<20} {'VERSION':<10} {'STATUS':<14} SOURCE[/header]")
            for record in records:
                label = format_status(record.status)
                style = status_style(record.status)
                if record.error and record.status != "ok":
                    label = f"{label}: {record.error}"
                console.print(
                    f"{record.id:<20} {record.version:<10} "
                    f"[{style}]{label:<14}[/{style}] {_source_label(record)}"
                )
            return 0

        if args.action == "verify":
            records = list_extensions(root)
            if not records:
                warn("No extensions installed.")
                return 0
            if args.json:
                print(json.dumps([record.to_dict() for record in records], indent=2))
            problems = []
            for record in records:
                if record.status not in {"ok", "api-mismatch"}:
                    problems.append(record)
                    warn(f"{record.id}: {format_status(record.status)}"
                         + (f" — {record.error}" if record.error else ""))
                elif record.checksum:
                    info(f"{record.id}: checksum matches ({record.checksum[:12]}…)")
                else:
                    info(f"{record.id}: no recorded checksum (installed manually or pre-upgrade)")
            if problems:
                error(f"{len(problems)} extension(s) need attention.")
                return 1
            success("All recorded extension checksums match.")
            return 0

        if args.action == "install":
            if not _confirm_trust(args.source, assume_yes=bool(getattr(args, "yes", False))):
                return 1
            records = install(
                args.source, root, ids=args.ids, ref=args.ref, force=args.force,
            )
            for record in records:
                msg = f"{record.status.capitalize()} {record.id} {record.version}"
                if record.error:
                    msg += f" ({record.error})"
                msg += f" -> {record.path}"
                (success if record.status == 'ok' else warn)(msg)
            warn("Extensions execute Python code when loaded; keep only trusted extensions installed.")
            return 0

        if args.action == "update":
            if not _confirm_trust(args.id or "<all recorded extensions>", assume_yes=bool(getattr(args, "yes", False))):
                return 1
            records = update(root, args.id, all=args.all)
            for record in records:
                msg = f"{record.status.capitalize()} {record.id} {record.version}"
                if record.error:
                    msg += f" ({record.error})"
                msg += f" -> {record.path}"
                (success if record.status == 'ok' else warn)(msg)
            warn("Extensions execute Python code when loaded; keep only trusted extensions installed.")
            return 0

        if args.action == "remove":
            removed = remove(root, args.id, force=args.force)
            success(f"Removed {removed}")
            return 0

        if args.action == "dir":
            print(str(root))
            return 0

        if args.action == "dirs":
            from ..config import Config
            cfg = Config(config_path=Path(config_path).expanduser()) if config_path else Config()
            dirs = cfg.core.extensions_dirs
            if not dirs:
                warn("(none configured)")
                return 0
            for p in dirs:
                console.print(str(p), markup=False)
            return 0

        if args.action == "set-dir":
            if bool(args.path) == bool(args.clear):
                raise ExtensionError("Provide a PATH or use --clear")
            from ..config import _default_config_path
            cfg_path = Path(config_path).expanduser() if config_path else _default_config_path()
            data = _load_config_json(cfg_path)
            if args.clear:
                data.pop("extensions_dir", None)
                data.pop("extensions_dirs", None)
                _write_config_json(cfg_path, data)
                success(f"Cleared extensions_dir(s) from {cfg_path}")
                return 0
            new_path = str(Path(args.path).expanduser())
            data["extensions_dir"] = new_path
            data.pop("extensions_dirs", None)
            _write_config_json(cfg_path, data)
            success(f"Saved extensions_dir = {new_path}")
            info(f"Config: {cfg_path}")
            return 0

        if args.action == "add-dir":
            from ..config import _default_config_path
            cfg_path = Path(config_path).expanduser() if config_path else _default_config_path()
            data = _load_config_json(cfg_path)
            current: list[str] = []
            raw_dirs = data.get("extensions_dirs")
            raw_dir = data.get("extensions_dir")
            if isinstance(raw_dirs, list):
                current = [str(x) for x in raw_dirs if isinstance(x, str) and x.strip()]
            elif isinstance(raw_dir, str) and raw_dir.strip():
                current = [raw_dir]
            new_path = str(Path(args.path).expanduser())
            if new_path not in current:
                current.append(new_path)
            data["extensions_dirs"] = current
            data.pop("extensions_dir", None)
            _write_config_json(cfg_path, data)
            success(f"Added extensions dir: {new_path}")
            info(f"Config: {cfg_path}")
            for p in current:
                console.print(f"  - {p}", markup=False)
            return 0

        if args.action == "remove-dir":
            from ..config import _default_config_path
            cfg_path = Path(config_path).expanduser() if config_path else _default_config_path()
            data = _load_config_json(cfg_path)
            raw_dirs = data.get("extensions_dirs")
            raw_dir = data.get("extensions_dir")
            current: list[str] = []
            if isinstance(raw_dirs, list):
                current = [str(x) for x in raw_dirs if isinstance(x, str) and x.strip()]
            elif isinstance(raw_dir, str) and raw_dir.strip():
                current = [raw_dir]
            target = str(Path(args.path).expanduser())
            new_list = [p for p in current if str(Path(p).expanduser()) != target]
            if len(new_list) == len(current):
                raise ExtensionError(f"Extensions dir not found in config: {target}")
            if new_list:
                data["extensions_dirs"] = new_list
            else:
                data.pop("extensions_dirs", None)
            data.pop("extensions_dir", None)
            _write_config_json(cfg_path, data)
            success(f"Removed extensions dir: {target}")
            info(f"Config: {cfg_path}")
            return 0
    except EigaError as exc:
        error(str(exc))
        return 1
    return 2
