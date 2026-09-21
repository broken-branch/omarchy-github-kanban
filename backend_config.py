"""Validated, atomic configuration storage for the kanban backend."""

from __future__ import annotations

import json
import os
from pathlib import Path
import re
import tempfile
from typing import Any


VERSION = 1
REPO_RE = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")
OWNER_RE = re.compile(r"^[A-Za-z0-9_.-]+$")


class DomainError(Exception):
    def __init__(self, code: str, message: str, retryable: bool = False):
        super().__init__(message)
        self.code = code
        self.message = message
        self.retryable = retryable


def config_path() -> Path:
    return Path.home() / ".config" / "omarchy-kanban" / "config.json"


def config_invalid() -> DomainError:
    return DomainError("config_invalid", f"{config_path()} is invalid.")


def validate_repo(value: str) -> str:
    if not REPO_RE.fullmatch(value):
        raise DomainError("invalid_repo", "Repository must be OWNER/REPO.")
    owner, name = value.split("/", 1)
    if owner == ".." or name == "..":
        raise DomainError("invalid_repo", "Repository must not contain a '..' segment.")
    return value


def validate_owner(value: str) -> str:
    if not OWNER_RE.fullmatch(value) or value == "..":
        raise DomainError("invalid_repo", "Owner must be a GitHub owner name.")
    return value


def canonical_path(value: str, require_directory: bool) -> str:
    candidate = Path(value)
    if not candidate.is_absolute():
        raise DomainError("invalid_path", "Project path must be absolute.")
    try:
        resolved = candidate.resolve(strict=False)
    except (OSError, RuntimeError):
        raise DomainError("invalid_path", "Project path is invalid.") from None
    if require_directory and not resolved.is_dir():
        raise DomainError("invalid_path", "Project path must be an existing directory.")
    return str(resolved)


def validate_path(value: str) -> str:
    return canonical_path(value, True)


def validate_stored_path(value: str) -> str:
    canonical = canonical_path(value, False)
    if canonical != value:
        raise config_invalid()
    return canonical


def checked_unique(values, validate, key=lambda value: value):
    checked = []
    folded = set()
    try:
        for value in values:
            value = validate(value)
            identity = key(value).casefold()
            if identity in folded:
                raise ValueError
            folded.add(identity)
            checked.append(value)
    except (DomainError, TypeError, ValueError):
        raise config_invalid() from None
    return checked


def validate_config(value: Any) -> dict[str, Any]:
    if not isinstance(value, dict) or value.get("version") != VERSION:
        raise config_invalid()
    active = value.get("activeRepo")
    repositories = value.get("repositories")
    if active is not None and not isinstance(active, str):
        raise config_invalid()
    if not isinstance(repositories, list):
        raise config_invalid()
    required_keys = {"version", "activeRepo", "repositories"}
    if "activeRepo" not in value or not (set(value) - required_keys).issubset({"access", "windows"}):
        raise config_invalid()

    checked: list[dict[str, Any]] = []
    seen: set[str] = set()
    try:
        for entry in repositories:
            if not isinstance(entry, dict) or set(entry) != {"repo", "path"}:
                raise ValueError
            repo = validate_repo(entry["repo"])
            if repo in seen:
                raise ValueError
            seen.add(repo)
            path = entry["path"]
            if path is not None:
                if not isinstance(path, str):
                    raise ValueError
                path = validate_stored_path(path)
            checked.append({"repo": repo, "path": path})
        if active is not None:
            validate_repo(active)
            if active not in seen:
                raise ValueError
    except (DomainError, KeyError, TypeError, ValueError):
        raise config_invalid() from None

    result = {"version": VERSION, "activeRepo": active, "repositories": checked}
    if "access" in value:
        access = value["access"]
        if not isinstance(access, dict):
            raise config_invalid()
        def validate_access(entry):
            owner, mode = entry
            validate_owner(owner)
            if mode not in {"selected", "gh", "pending"}:
                raise ValueError
            return entry
        result["access"] = dict(checked_unique(access.items(), validate_access, key=lambda entry: entry[0]))
    if "windows" in value:
        windows = value["windows"]
        if not isinstance(windows, list):
            raise config_invalid()
        result["windows"] = checked_unique(windows, validate_repo)
    return result


def load_config() -> dict[str, Any]:
    path = config_path()
    try:
        raw = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return {"version": VERSION, "activeRepo": None, "repositories": []}
    except OSError:
        raise config_invalid() from None
    try:
        return validate_config(json.loads(raw))
    except (json.JSONDecodeError, UnicodeDecodeError):
        raise config_invalid() from None


def write_config(config: dict[str, Any]) -> None:
    path = config_path()
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        fd, temporary = tempfile.mkstemp(prefix=".config.", suffix=".tmp", dir=path.parent)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                json.dump(config, handle, ensure_ascii=False, separators=(",", ":"))
                handle.write("\n")
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(temporary, path)
            directory_fd = os.open(path.parent, os.O_RDONLY)
            try:
                os.fsync(directory_fd)
            finally:
                os.close(directory_fd)
        except BaseException:
            try:
                os.unlink(temporary)
            except FileNotFoundError:
                pass
            raise
    except OSError:
        raise DomainError("backend_error", "Configuration could not be saved.") from None


def configured_entry(config: dict[str, Any], repo: str) -> dict[str, Any]:
    validate_repo(repo)
    for entry in config["repositories"]:
        if entry["repo"] == repo:
            return entry
    raise DomainError("not_found", "Repository is not configured.")
