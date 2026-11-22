"""Parse a proposal into edits, apply them safely, compute diff stats, roll back on failure."""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

from .errors import ProposalError, SecurityError
from .paths import check_editable, normalize_relative, resolve_inside


@dataclass
class Edit:
    path: str
    action: str            # "replace" | "create"
    search: str = ""
    replace: str = ""
    content: str = ""


@dataclass
class AppliedPatch:
    originals: dict[str, bytes | None] = field(default_factory=dict)  # rel -> original bytes (None = new)
    files: list[str] = field(default_factory=list)


def parse_edits(raw_edits: object) -> list[Edit]:
    if not isinstance(raw_edits, list) or not raw_edits:
        raise ProposalError("proposal has no edits")
    edits: list[Edit] = []
    for i, e in enumerate(raw_edits):
        if not isinstance(e, dict):
            raise ProposalError(f"edit {i} is not an object")
        action = e.get("action", "replace")
        if action not in ("replace", "create"):
            raise ProposalError(f"edit {i}: unsupported action {action!r}")
        try:
            path = normalize_relative(str(e.get("path", "")))
        except SecurityError as ex:
            raise ProposalError(f"edit {i}: {ex}") from None
        if action == "replace":
            s, r = e.get("search"), e.get("replace")
            if not isinstance(s, str) or not s or not isinstance(r, str):
                raise ProposalError(f"edit {i}: 'search' (non-empty) and 'replace' strings are required")
            edits.append(Edit(path, action, search=s, replace=r))
        else:
            c = e.get("content")
            if not isinstance(c, str) or not c:
                raise ProposalError(f"edit {i}: 'content' is required for create")
            edits.append(Edit(path, action, content=c))
    return edits


def _decode(b: bytes, rel: str) -> str:
    try:
        return b.decode("utf-8")
    except UnicodeDecodeError:
        raise ProposalError(f"{rel}: not a UTF-8 text file") from None


def plan_edits(repo_root: Path, edits: list[Edit], allowed: list[str], restricted: list[str]) -> dict[str, tuple[bytes | None, bytes]]:
    """Validate and compute resulting bytes for every touched file. Does not write anything."""
    result: dict[str, tuple[bytes | None, bytes]] = {}
    for e in edits:
        check_editable(e.path, allowed, restricted)
        target = resolve_inside(repo_root, e.path)
        if e.path in result:
            before, current_b = result[e.path]
        else:
            before = target.read_bytes() if target.is_file() else None
            current_b = before
        if e.action == "create":
            if before is not None or target.exists():
                raise ProposalError(f"{e.path}: create requested but file already exists")
            if not target.parent.exists():
                raise ProposalError(f"{e.path}: parent directory does not exist")
            result[e.path] = (None, e.content.encode("utf-8"))
            continue
        if current_b is None:
            raise ProposalError(f"{e.path}: file does not exist")
        text = _decode(current_b, e.path)
        crlf = "\r\n" in text
        search, repl = (e.search.replace("\n", "\r\n"), e.replace.replace("\n", "\r\n")) if crlf and "\r\n" not in e.search else (e.search, e.replace)
        count = text.count(search)
        if count != 1:
            raise ProposalError(f"{e.path}: 'search' text must match exactly once (found {count})")
        if search == repl:
            raise ProposalError(f"{e.path}: edit is a no-op")
        result[e.path] = (before, text.replace(search, repl, 1).encode("utf-8"))
    return result


def apply_plan(repo_root: Path, plan: dict[str, tuple[bytes | None, bytes]]) -> AppliedPatch:
    applied = AppliedPatch()
    try:
        for rel, (before, after) in plan.items():
            target = resolve_inside(repo_root, rel)
            applied.originals[rel] = before
            target.write_bytes(after)
            applied.files.append(rel)
    except Exception:
        rollback(repo_root, applied)
        raise
    return applied


def rollback(repo_root: Path, applied: AppliedPatch) -> None:
    """Restore exactly the files we touched (the tree was verified clean beforehand)."""
    for rel, before in applied.originals.items():
        target = Path(repo_root) / rel
        if before is None:
            target.unlink(missing_ok=True)
        else:
            target.write_bytes(before)


_VERSION_LINE = re.compile(r"(?i)^\s*[\"']?(?:__version__|version)[\"']?\s*[:=]")
_COMMENT_PREFIX = {
    ".py": ("#",), ".sh": ("#",), ".yml": ("#",), ".yaml": ("#",), ".toml": ("#",), ".rb": ("#",),
    ".js": ("//", "/*", "*"), ".jsx": ("//", "/*", "*"), ".ts": ("//", "/*", "*"), ".tsx": ("//", "/*", "*"),
    ".go": ("//", "/*", "*"), ".java": ("//", "/*", "*"), ".css": ("/*", "*"),
}
DOC_SUFFIXES = (".md", ".mdx", ".rst", ".txt")


def changed_lines(diff: str) -> tuple[list[str], list[str]]:
    added = [ln[1:] for ln in diff.splitlines() if ln.startswith("+") and not ln.startswith("+++")]
    removed = [ln[1:] for ln in diff.splitlines() if ln.startswith("-") and not ln.startswith("---")]
    return added, removed


def meaningfulness_problems(diff: str, files: list[str]) -> list[str]:
    """Reject no-op, whitespace-only, comment-only, version-only and empty diffs."""
    problems: list[str] = []
    added, removed = changed_lines(diff)
    if not added and not removed:
        return ["diff is empty (no-op change)"]
    if "".join("".join(added).split()) == "".join("".join(removed).split()):
        problems.append("change only alters whitespace or line order")
    all_changed = added + removed
    code_files = [f for f in files if not f.lower().endswith(DOC_SUFFIXES)]
    if code_files and not any(f.lower().endswith(DOC_SUFFIXES) for f in files):
        suffixes = {Path(f).suffix.lower() for f in code_files}
        prefixes = tuple(p for s in suffixes for p in _COMMENT_PREFIX.get(s, ()))
        if prefixes and all((not ln.strip()) or ln.strip().startswith(prefixes) for ln in all_changed):
            problems.append("change only adds or edits code comments (artificial change)")
    nonblank = [ln for ln in all_changed if ln.strip()]
    if nonblank and all(_VERSION_LINE.match(ln) for ln in nonblank):
        problems.append("change only bumps a version number")
    return problems
