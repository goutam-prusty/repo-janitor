"""Pick one bounded task: configured tasks first, then TODO/FIXME markers in allowed paths."""
from __future__ import annotations

import hashlib
import re
import time
from dataclasses import dataclass, field

from .config import RepoConfig
from .errors import SecurityError
from .git_manager import GitManager
from .paths import check_editable

TODO_RE = re.compile(r"\b(TODO|FIXME)\b[:(\s].{8,}")
COOLDOWN_DAYS = 30
MAX_TODO_CANDIDATES = 200
SKIP_SUFFIXES = (".min.js", ".map", ".svg", ".json", ".lock", ".png", ".jpg", ".snap")


@dataclass
class Task:
    id: str
    title: str
    description: str
    files: list[str] = field(default_factory=list)
    source: str = "configured"      # configured | todo
    focus_line: int | None = None


def _todo_id(path: str, text: str) -> str:
    return "todo-" + hashlib.sha1(f"{path}:{text.strip()}".encode()).hexdigest()[:10]


def find_todos(git: GitManager, repo: RepoConfig, restricted_extra: list[str]) -> list[Task]:
    proc = git.run("grep", "-n", "-I", "-E", r"(TODO|FIXME)", check=False)
    tasks: list[Task] = []
    restricted = repo.restricted_paths + restricted_extra
    for ln in proc.stdout.splitlines():
        m = re.match(r"^(.*?):(\d+):(.*)$", ln)
        if not m:
            continue
        rel, lineno, text = m.group(1), int(m.group(2)), m.group(3)
        if rel.lower().endswith(SKIP_SUFFIXES) or not TODO_RE.search(text):
            continue
        try:
            check_editable(rel, repo.allowed_paths, restricted)
        except SecurityError:
            continue
        tasks.append(Task(_todo_id(rel, text), f"Resolve marker in {rel}:{lineno}",
                          f"Marker text: {text.strip()[:240]}", [rel], "todo", lineno))
        if len(tasks) >= MAX_TODO_CANDIDATES:
            break
    return tasks


def attempted_recently(history: dict, task_id: str, now: float | None = None) -> bool:
    rec = history.get(task_id)
    if not rec:
        return False
    if rec.get("outcome") == "committed":
        return True
    return (now or time.time()) - rec.get("ts", 0) < COOLDOWN_DAYS * 86400


def select_task(repo: RepoConfig, git: GitManager, history: dict, restricted_extra: list[str]) -> Task | None:
    for t in repo.tasks:
        if not attempted_recently(history, t.id):
            return Task(t.id, t.title, t.description, list(t.files), "configured")
    if repo.scan_todos:
        for t in find_todos(git, repo, restricted_extra):
            if not attempted_recently(history, t.id):
                return t
    return None
