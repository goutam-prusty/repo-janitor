"""Path policy: what a patch may touch. Restricted always wins over allowed."""
from __future__ import annotations

import os
import re
from functools import lru_cache
from pathlib import Path, PurePosixPath

from .errors import SecurityError
from .secret_scanner import is_sensitive_filename

# Never editable by the agent, whatever the config says.
ALWAYS_RESTRICTED = [
    ".git/**", "**/.git/**", ".github/**", "**/.github/**", ".gitmodules", ".gitattributes",
    "**/LICENSE", "**/LICENSE.*", "**/LICENSE-*", "**/LICENCE*", "**/NOTICE", "**/COPYING*",
    "**/*.lock", "**/package-lock.json", "**/yarn.lock", "**/pnpm-lock.yaml", "**/bun.lock",
    "**/bun.lockb", "**/uv.lock", "**/poetry.lock", "**/Pipfile.lock", "**/go.sum",
    "**/Dockerfile*", "**/docker-compose*", "**/.dockerignore",
    "**/alembic/**", "**/alembic_tenants/**", "**/migrations/**", "**/prisma/migrations/**",
    "**/*.pem", "**/*.key", "**/.env", "**/.env.*", "**/secrets*",
    "**/.gitlab-ci.yml", "**/Jenkinsfile", "**/CODEOWNERS", "**/SECURITY.md",
    "**/.npmrc", "**/.pypirc", "**/.netrc",
]


@lru_cache(maxsize=1024)
def glob_to_regex(glob: str) -> re.Pattern[str]:
    """`**` crosses directories, `*` and `?` do not. Matching is on POSIX relative paths."""
    i, out = 0, ""
    while i < len(glob):
        c = glob[i]
        if c == "*":
            if glob[i:i + 3] == "**/":
                out += "(?:.*/)?"
                i += 3
                continue
            if glob[i:i + 2] == "**":
                out += ".*"
                i += 2
                continue
            out += "[^/]*"
        elif c == "?":
            out += "[^/]"
        else:
            out += re.escape(c)
        i += 1
    return re.compile("^" + out + "$")


def matches_any(rel: str, globs: list[str]) -> bool:
    return any(glob_to_regex(g).match(rel) for g in globs)


def normalize_relative(path: str) -> str:
    """Return a clean POSIX relative path or raise SecurityError."""
    if not isinstance(path, str) or not path.strip():
        raise SecurityError("empty path")
    if "\x00" in path:
        raise SecurityError("NUL byte in path")
    p = path.strip().replace("\\", "/")
    if p.startswith("/") or re.match(r"^[A-Za-z]:", p) or p.startswith("~"):
        raise SecurityError(f"absolute path not allowed: {path!r}")
    parts = PurePosixPath(p).parts
    if any(part == ".." for part in parts):
        raise SecurityError(f"path traversal not allowed: {path!r}")
    clean = PurePosixPath(*[x for x in parts if x != "."]).as_posix()
    if clean in ("", "."):
        raise SecurityError("path resolves to repository root")
    return clean


def resolve_inside(repo_root: Path, rel: str) -> Path:
    """Resolve rel under repo_root; reject escapes and symlinks anywhere on the path."""
    root = Path(repo_root).resolve()
    cur = root
    for part in PurePosixPath(rel).parts:
        cur = cur / part
        if cur.is_symlink():
            raise SecurityError(f"symlink in path not allowed: {rel!r}")
    resolved = cur.resolve()
    try:
        resolved.relative_to(root)
    except ValueError:
        raise SecurityError(f"path escapes the repository: {rel!r}") from None
    return resolved


def check_editable(rel: str, allowed: list[str], restricted: list[str]) -> None:
    """Raise SecurityError unless rel may be modified."""
    if matches_any(rel, ALWAYS_RESTRICTED):
        raise SecurityError(f"{rel}: path is permanently restricted")
    if is_sensitive_filename(rel):
        raise SecurityError(f"{rel}: sensitive file")
    if matches_any(rel, restricted):
        raise SecurityError(f"{rel}: path is in a restricted area")
    if not matches_any(rel, allowed):
        raise SecurityError(f"{rel}: path is not inside the repository's allowed_paths")


def check_readable(rel: str, allowed: list[str], restricted: list[str], readable: list[str] | tuple[str, ...] = ()) -> None:
    """Context files: everything editable, plus the repository's read-only `readable_paths`.
    Permanently restricted, sensitive and restricted paths are never sent to the LLM, whatever readable_paths says."""
    if readable and matches_any(rel, list(readable)):
        check_editable(rel, ["**"], restricted)      # same deny rules, but the allow-list is the readable globs
        return
    check_editable(rel, allowed, restricted)


def is_within(path: Path, parent: Path) -> bool:
    try:
        Path(os.path.realpath(path)).relative_to(Path(os.path.realpath(parent)))
        return True
    except ValueError:
        return False
