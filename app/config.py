"""Load and validate settings.yaml and repositories.yaml. No secrets live in these files."""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

from .errors import ConfigError

MAX_REPOSITORIES = 5
MODES = ("dry_run", "assisted", "autonomous")
WEEKDAYS = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")
FORBIDDEN_EXECUTABLES = {"sh", "bash", "zsh", "fish", "cmd", "cmd.exe", "powershell", "powershell.exe", "pwsh"}
# Security switches that may be present in YAML but may never be turned off.
MANDATORY_TRUE = (
    ("security", "repository_allowlist_only"),
    ("security", "reject_dirty_worktrees"),
    ("security", "scan_secrets"),
    ("security", "forbid_workflow_changes"),
    ("git", "verify_remote"),
    ("git", "forbid_force_push"),
)
SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,62}$")
FORK_RE = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")


@dataclass
class CommandSpec:
    id: str
    argv: list[str]
    cwd: str = "."
    timeout: int = 300
    modifies_files: bool = False


@dataclass
class TaskSpec:
    id: str
    title: str
    description: str
    files: list[str] = field(default_factory=list)
    test_commands: list[str] = field(default_factory=list)


@dataclass
class RepoConfig:
    name: str
    path: str
    enabled: bool
    fork: str                  # "owner/name" of the authorised fork (origin)
    upstream: str              # "owner/name" of the canonical upstream
    default_branch: str = "main"
    knowledge_dir: str = ""    # folder name under knowledge/projects
    weight: int = 1
    allowed_paths: list[str] = field(default_factory=list)
    restricted_paths: list[str] = field(default_factory=list)
    readable_paths: list[str] = field(default_factory=list)      # read-only context (never editable); restricted still wins
    commands: dict[str, CommandSpec] = field(default_factory=dict)
    test_commands: list[str] = field(default_factory=list)
    baseline_commands: list[str] = field(default_factory=list)   # must pass BEFORE the LLM is called
    tasks: list[TaskSpec] = field(default_factory=list)
    scan_todos: bool = True
    require_compliance_review: bool = False
    compliance_review_done: bool = False

    @property
    def fork_owner(self) -> str:
        return self.fork.split("/")[0]

    @property
    def upstream_owner(self) -> str:
        return self.upstream.split("/")[0]


@dataclass
class Settings:
    raw: dict[str, Any]
    base_dir: Path
    repositories: list[RepoConfig]

    def get(self, *keys: str, default: Any = None) -> Any:
        cur: Any = self.raw
        for k in keys:
            if not isinstance(cur, dict) or k not in cur:
                return default
            cur = cur[k]
        return cur

    # convenient resolved paths
    def _path(self, key: str, default: str) -> Path:
        p = Path(str(self.get("paths", key, default=default))).expanduser()
        return p if p.is_absolute() else (self.base_dir / p)

    @property
    def state_dir(self) -> Path:
        return self._path("state_dir", "state")

    @property
    def log_dir(self) -> Path:
        return self._path("log_dir", "logs")

    @property
    def knowledge_dir(self) -> Path:
        return self._path("knowledge_dir", "knowledge")

    @property
    def mode(self) -> str:
        return self.get("execution", "mode", default="dry_run")


DEFAULTS: dict[str, Any] = {
    "application": {"name": "repo-janitor", "timezone": "Asia/Kolkata"},
    "paths": {"state_dir": "state", "log_dir": "logs", "knowledge_dir": "knowledge"},
    "llm": {
        "provider": "gemini", "model": "", "temperature": 0.2, "max_tokens": 4000, "timeout": 90,
        "api_key_env": "GEMINI_API_KEY", "base_url": "", "max_retries": 3,
        "daily_request_budget": 40, "max_requests_per_run": 3, "max_input_chars": 24000,
        "allow_paid_models": False, "save_prompts": False,
    },
    "scheduler": {
        "enabled": False,
        "working_days": ["monday", "tuesday", "wednesday", "thursday", "friday"],
        "window_start": "10:00", "daily_window_hours": 8, "window_start_jitter_minutes": 30,
        "jitter_minutes": 15, "minimum_interval_minutes": 90, "maximum_interval_minutes": 150,
    },
    "execution": {
        "mode": "dry_run", "max_tasks_per_day": 3, "max_files_per_task": 3, "max_changed_lines": 50,
        "max_context_files": 4, "max_file_chars": 12000,
    },
    "git": {
        "automatic_commit": False, "automatic_push": False, "verify_remote": True, "forbid_force_push": True,
        "remote_name": "origin", "upstream_remote_name": "upstream", "branch_prefix": "repo-janitor/",
        "automation_name": "Repo Janitor Bot", "automation_email": "repo-janitor@users.noreply.github.com",
        "human_name": "", "human_email": "", "use_human_identity_when_approved": False,
    },
    "github": {"token_env": "GITHUB_TOKEN", "verify_fork_via_api": False},
    "security": {
        "repository_allowlist_only": True, "reject_dirty_worktrees": True, "scan_secrets": True,
        "forbid_workflow_changes": True,
    },
}


def _merge(base: dict, over: dict) -> dict:
    out = dict(base)
    for k, v in (over or {}).items():
        out[k] = _merge(out[k], v) if isinstance(v, dict) and isinstance(out.get(k), dict) else v
    return out


def _load_yaml(path: Path) -> dict:
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    except FileNotFoundError:
        raise ConfigError(f"config file not found: {path}") from None
    except yaml.YAMLError as e:
        raise ConfigError(f"invalid YAML in {path}: {e}") from None
    if not isinstance(data, dict):
        raise ConfigError(f"{path} must contain a mapping at the top level")
    return data


def _parse_repo(d: dict, idx: int) -> RepoConfig:
    where = f"repositories[{idx}]"
    for req in ("name", "path", "fork", "upstream"):
        if req not in d or (req != "path" and not d[req]):
            raise ConfigError(f"{where}: missing required key '{req}'")
    name = str(d["name"])
    if not SLUG_RE.match(name):
        raise ConfigError(f"{where}: name '{name}' must be a lowercase slug")
    for key in ("fork", "upstream"):
        if not FORK_RE.match(str(d[key])):
            raise ConfigError(f"{where}: '{key}' must look like owner/name")
    if str(d["fork"]).lower() == str(d["upstream"]).lower():
        raise ConfigError(f"{where}: fork and upstream must differ (never work on upstream)")
    cmds: dict[str, CommandSpec] = {}
    for cid, c in (d.get("commands") or {}).items():
        argv = c.get("argv")
        if not isinstance(argv, list) or not argv or not all(isinstance(a, str) for a in argv):
            raise ConfigError(f"{where}.commands.{cid}: argv must be a non-empty list of strings")
        if Path(argv[0]).name.lower() in FORBIDDEN_EXECUTABLES or "-c" in argv[1:2]:
            raise ConfigError(f"{where}.commands.{cid}: shell interpreters are not allowed")
        if str(c.get("cwd", ".")).startswith(("/", "..")) or ".." in Path(str(c.get("cwd", "."))).parts:
            raise ConfigError(f"{where}.commands.{cid}: cwd must be relative and inside the repository")
        cmds[cid] = CommandSpec(cid, argv, str(c.get("cwd", ".")), int(c.get("timeout", 300)),
                                bool(c.get("modifies_files", False)))
    tests = list(d.get("test_commands") or [])
    unknown = [t for t in tests + list(d.get("baseline_commands") or []) if t not in cmds]
    if unknown:
        raise ConfigError(f"{where}: test/baseline command references unknown command '{unknown[0]}'")
    if d.get("baseline_commands") is not None:
        baseline = list(d["baseline_commands"])
    else:  # default: every test command that does not depend on the patch
        baseline = [t for t in tests if "{changed_files}" not in cmds[t].argv]
    for b in baseline:
        if "{changed_files}" in cmds[b].argv:
            raise ConfigError(f"{where}: baseline command '{b}' cannot use {{changed_files}}")
    tasks = []
    for t in d.get("tasks") or []:
        if not t.get("id") or not t.get("title"):
            raise ConfigError(f"{where}: every task needs 'id' and 'title'")
        ttests = list(t.get("test_commands") or [])
        for x in ttests:
            if x not in cmds:
                raise ConfigError(f"{where}: task '{t['id']}' references unknown command '{x}'")
        tasks.append(TaskSpec(str(t["id"]), str(t["title"]), str(t.get("description", "")),
                              list(t.get("files") or []), ttests))
    return RepoConfig(
        name=name, path=str(d["path"] or ""), enabled=bool(d.get("enabled", False)),
        fork=str(d["fork"]), upstream=str(d["upstream"]),
        default_branch=str(d.get("default_branch", "main")),
        knowledge_dir=str(d.get("knowledge_dir") or name.replace("-", "_")),
        weight=max(1, int(d.get("weight", 1))),
        allowed_paths=list(d.get("allowed_paths") or []),
        restricted_paths=list(d.get("restricted_paths") or []),
        readable_paths=list(d.get("readable_paths") or []),
        commands=cmds, test_commands=tests, baseline_commands=baseline, tasks=tasks,
        scan_todos=bool(d.get("scan_todos", True)),
        require_compliance_review=bool(d.get("require_compliance_review", False)),
        compliance_review_done=bool(d.get("compliance_review_done", False)),
    )


def validate(settings: Settings) -> list[str]:
    """Return a list of human-readable problems (empty list = valid)."""
    problems: list[str] = []
    s = settings
    if s.mode not in MODES:
        problems.append(f"execution.mode must be one of {MODES}")
    for sec, key in MANDATORY_TRUE:
        if s.get(sec, key) is not True:
            problems.append(f"{sec}.{key} must stay true (security checks cannot be disabled)")
    if s.get("llm", "allow_paid_models") is True:
        problems.append("llm.allow_paid_models must be false: Repo Janitor never silently uses paid models")
    for d in s.get("scheduler", "working_days", default=[]):
        if str(d).lower() not in WEEKDAYS:
            problems.append(f"scheduler.working_days: unknown day '{d}'")
    sch = s.raw["scheduler"]
    if sch["minimum_interval_minutes"] > sch["maximum_interval_minutes"]:
        problems.append("scheduler.minimum_interval_minutes must be <= maximum_interval_minutes")
    if not 1 <= sch["daily_window_hours"] <= 24:
        problems.append("scheduler.daily_window_hours must be between 1 and 24")
    if not re.match(r"^\d{1,2}:\d{2}$", str(sch["window_start"])):
        problems.append("scheduler.window_start must look like HH:MM")
    ex = s.raw["execution"]
    for key in ("max_tasks_per_day", "max_files_per_task", "max_changed_lines"):
        if not isinstance(ex[key], int) or ex[key] < 1:
            problems.append(f"execution.{key} must be a positive integer")
    names = [r.name for r in s.repositories]
    if len(names) != len(set(names)):
        problems.append("repository names must be unique")
    if len(names) > MAX_REPOSITORIES:
        problems.append(f"at most {MAX_REPOSITORIES} repositories may be configured")
    for k in ("api_key_env",):
        if re.search(r"[^A-Z0-9_]", str(s.get("llm", k, default=""))):
            problems.append(f"llm.{k} must be an environment variable NAME, not a key")
    for r in s.repositories:
        if r.enabled and not r.path.strip():
            problems.append(f"{r.name}: enabled but path is empty")
        if r.enabled and not r.allowed_paths:
            problems.append(f"{r.name}: enabled repositories need at least one allowed_paths glob")
        if r.enabled and r.require_compliance_review and not r.compliance_review_done:
            problems.append(f"{r.name}: licence compliance review is not marked done; keep it disabled")
    return problems


def load_settings(settings_path: Path, repos_path: Path | None = None) -> Settings:
    settings_path = Path(settings_path)
    raw = _merge(DEFAULTS, _load_yaml(settings_path))
    repos_path = Path(repos_path) if repos_path else settings_path.with_name("repositories.yaml")
    repo_raw = _load_yaml(repos_path).get("repositories") or []
    if not isinstance(repo_raw, list):
        raise ConfigError("'repositories' must be a list")
    repos = [_parse_repo(d, i) for i, d in enumerate(repo_raw)]
    # base_dir: the project root (parent of config/)
    base = settings_path.resolve().parent.parent
    settings = Settings(raw=raw, base_dir=base, repositories=repos)
    problems = validate(settings)
    if problems:
        raise ConfigError("; ".join(problems))
    return settings
