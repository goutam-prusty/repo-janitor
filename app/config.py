"""Load and validate settings.yaml and repositories.yaml. No secrets live in these files."""
from __future__ import annotations

import ipaddress
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

import yaml

from .errors import ConfigError
from .secret_scanner import scan_text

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

# ---- multi-provider routing / independent reviewer (both optional, both disabled by default) ----
PROVIDER_TYPES = ("gemini", "openai_compatible")
MAX_PROVIDERS = 8
PROVIDER_KEYS = ("id", "provider", "model", "api_key_env", "base_url")
ENV_NAME_RE = re.compile(r"^[A-Z_][A-Z0-9_]{0,63}$")
MODEL_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:/@+\-]{0,127}$")
PLACEHOLDER_PREFIX = "REPLACE_WITH_"          # shipped in the example file; refused once a feature using it is enabled
# Environment variables that hold other credentials and must never be sent to an LLM endpoint.
RESERVED_CREDENTIAL_ENVS = {"GITHUB_TOKEN", "GH_TOKEN", "GITHUB_PAT"}
# Fallback is allowed ONLY for these two situations. Any other key (e.g. on_auth_error, on_quota_exhausted) is rejected.
FALLBACK_FLAGS = ("on_service_unavailable", "on_temporary_rate_limit")
FALLBACK_LIMITS = {"attempts_per_provider": (1, 5), "max_total_attempts": (1, 20),
                   "rate_limit_cooldown_seconds": (1, 3600)}
ROUTING_KEYS = ("enabled", "order", "fallback")
REVIEWER_KEYS = ("enabled", "providers", "max_tokens", "max_diff_chars")


def _is_loopback(host: str) -> bool:
    if host == "localhost":
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


def endpoint_problem(url: Any) -> str | None:
    """Strict check of an endpoint URL. Returns a problem description or None. HTTPS is mandatory unless loopback."""
    if not isinstance(url, str) or not url or url != url.strip():
        return "must be a non-empty URL without surrounding whitespace"
    if any(ch.isspace() or ord(ch) < 32 or ch == "\\" for ch in url):
        return "contains whitespace, control or backslash characters"
    try:
        parts = urlsplit(url)
        parts.port  # noqa: B018  (raises ValueError on an invalid port)
    except ValueError:
        return "is not a well-formed URL"
    if parts.scheme not in ("http", "https"):
        return "scheme must be https (http is allowed only for localhost / loopback addresses)"
    host = parts.hostname
    if not host:
        return "has no host"
    if "@" in parts.netloc or parts.username or parts.password:
        return "must not embed credentials; keys come from the api_key_env environment variable"
    if parts.query or parts.fragment:
        return "must not contain a query string or fragment"
    if parts.scheme == "http" and not _is_loopback(host):
        return "must use https for non-local endpoints (plain http is allowed only for localhost / loopback)"
    return None


def provider_family(provider: str, base_url: str = "") -> str:
    """Identity used for reviewer independence: the vendor/endpoint, not the model or the config entry id."""
    if provider == "gemini":
        return "gemini"
    parts = urlsplit(base_url or "")
    host = (parts.hostname or "").lower()
    try:
        port = parts.port
    except ValueError:
        port = None
    return f"{provider}:{host}{f':{port}' if port else ''}"


@dataclass(frozen=True)
class ProviderSpec:
    """One explicitly configured provider entry. Holds the NAME of the key variable, never a key."""
    id: str
    provider: str
    model: str
    api_key_env: str
    base_url: str = ""

    @property
    def family(self) -> str:
        return provider_family(self.provider, self.base_url)


def _is_int(v: Any) -> bool:
    return type(v) is int  # bool is an int subclass and must not pass


def parse_providers(llm: dict, github_token_env: str = "GITHUB_TOKEN") -> tuple[dict[str, ProviderSpec], list[str]]:
    """Validate llm.providers. Returns (specs by id, problems). Strict: unknown keys, duplicates, bad values all reject."""
    problems: list[str] = []
    raw = llm.get("providers")
    if raw is None:
        raw = []
    if not isinstance(raw, list):
        return {}, ["llm.providers must be a list of provider entries"]
    if len(raw) > MAX_PROVIDERS:
        problems.append(f"llm.providers: at most {MAX_PROVIDERS} providers may be configured")
    specs: dict[str, ProviderSpec] = {}
    env_family: dict[str, str] = {}
    for i, e in enumerate(raw):
        where = f"llm.providers[{i}]"
        if not isinstance(e, dict):
            problems.append(f"{where} must be a mapping")
            continue
        for k in e:
            if k not in PROVIDER_KEYS:
                hint = " (credentials never go in YAML: use api_key_env)" if "key" in str(k).lower() \
                    or "token" in str(k).lower() or "secret" in str(k).lower() else ""
                problems.append(f"{where}: unknown key '{k}'{hint}")
        pid, ptype = e.get("id"), e.get("provider")
        model, env, base = e.get("model"), e.get("api_key_env"), e.get("base_url", "")
        ok = True
        if not isinstance(pid, str) or not SLUG_RE.match(pid):
            problems.append(f"{where}: id must be a lowercase slug (letters, digits, '_' or '-')")
            ok = False
        elif pid in specs:
            problems.append(f"{where}: duplicate provider id '{pid}'")
            ok = False
        if ptype not in PROVIDER_TYPES:
            problems.append(f"{where}: provider must be one of {PROVIDER_TYPES}")
            ok = False
        if not isinstance(model, str) or not model.strip():
            problems.append(f"{where}: model is missing (choose it explicitly; models are never auto-selected)")
            ok = False
        elif not MODEL_RE.match(model):
            problems.append(f"{where}: model id contains unsupported characters")
            ok = False
        if not isinstance(env, str) or not ENV_NAME_RE.match(env) or scan_text(env):
            problems.append(f"{where}: api_key_env must be an environment variable NAME (UPPER_SNAKE_CASE), not a key")
            ok = False
        elif env in RESERVED_CREDENTIAL_ENVS or env == github_token_env:
            problems.append(f"{where}: api_key_env '{env}' holds a different credential and cannot be used for an LLM")
            ok = False
        if base is None:
            base = ""
        if ptype == "gemini":
            if base:
                problems.append(f"{where}: base_url must be empty for gemini (the official SDK endpoint is fixed)")
                ok = False
        elif ptype == "openai_compatible":
            bad = endpoint_problem(base) if base else "is required for openai_compatible"
            if bad:
                problems.append(f"{where}: base_url {bad}")
                ok = False
        if not ok:
            continue
        spec = ProviderSpec(pid, ptype, model.strip(), env, base.rstrip("/") if base else "")
        # One key variable may not be shared across different vendors/endpoints: that would send a key to a third party.
        if env_family.setdefault(env, spec.family) != spec.family:
            problems.append(f"{where}: api_key_env '{env}' is already used by a different provider endpoint")
            continue
        specs[pid] = spec
    return specs, problems


def _id_list(value: Any, name: str, known: dict[str, ProviderSpec], problems: list[str]) -> list[str]:
    if value is None:
        value = []
    if not isinstance(value, list) or not all(isinstance(v, str) for v in value):
        problems.append(f"{name} must be a list of provider ids")
        return []
    if len(value) != len(set(value)):
        problems.append(f"{name} must not list a provider twice")
    for v in value:
        if v not in known:
            problems.append(f"{name}: unknown provider id '{v}' (define it under llm.providers)")
    return [v for v in value if v in known]


def _validate_llm_extensions(llm: dict, github_token_env: str) -> list[str]:
    """Strict validation of llm.providers / llm.routing / llm.reviewer. Everything here is optional and off by default."""
    specs, problems = parse_providers(llm, github_token_env)
    routing, reviewer = llm.get("routing"), llm.get("reviewer")
    used: list[str] = []                                   # provider ids that an enabled feature will actually call

    if not isinstance(routing, dict):
        problems.append("llm.routing must be a mapping")
    else:
        for k in routing:
            if k not in ROUTING_KEYS:
                problems.append(f"llm.routing: unknown key '{k}'")
        if not isinstance(routing.get("enabled"), bool):
            problems.append("llm.routing.enabled must be true or false")
        order = _id_list(routing.get("order"), "llm.routing.order", specs, problems)
        if routing.get("enabled") is True:
            if not order:
                problems.append("llm.routing.order must list at least one provider id when routing is enabled")
            used += order
        fb = routing.get("fallback")
        if not isinstance(fb, dict):
            problems.append("llm.routing.fallback must be a mapping")
        else:
            for k, v in fb.items():
                if k in FALLBACK_FLAGS:
                    if not isinstance(v, bool):
                        problems.append(f"llm.routing.fallback.{k} must be true or false")
                elif k in FALLBACK_LIMITS:
                    lo, hi = FALLBACK_LIMITS[k]
                    if not _is_int(v) or not lo <= v <= hi:
                        problems.append(f"llm.routing.fallback.{k} must be an integer between {lo} and {hi}")
                else:
                    problems.append(f"llm.routing.fallback.{k} is not a permitted fallback policy: fallback exists only "
                                    f"for {', '.join(FALLBACK_FLAGS)}, never for auth, billing, quota or request errors")

    if not isinstance(reviewer, dict):
        problems.append("llm.reviewer must be a mapping")
    else:
        for k in reviewer:
            if k not in REVIEWER_KEYS:
                problems.append(f"llm.reviewer: unknown key '{k}'")
        if not isinstance(reviewer.get("enabled"), bool):
            problems.append("llm.reviewer.enabled must be true or false")
        cands = _id_list(reviewer.get("providers"), "llm.reviewer.providers", specs, problems)
        if reviewer.get("enabled") is True:
            if not cands:
                problems.append("llm.reviewer.providers must list at least one provider id when the reviewer is enabled")
            used += cands
        for key, lo, hi in (("max_tokens", 1, 4000), ("max_diff_chars", 500, 100000)):
            v = reviewer.get(key)
            if not _is_int(v) or not lo <= v <= hi:
                problems.append(f"llm.reviewer.{key} must be an integer between {lo} and {hi}")

    for pid in dict.fromkeys(used):
        if specs[pid].model.startswith(PLACEHOLDER_PREFIX):
            problems.append(f"provider '{pid}' still has the placeholder model id; set a real model you have verified "
                            f"is available (and free, if that matters to you) for your account")
    return problems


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

    @property
    def provider_specs(self) -> dict[str, ProviderSpec]:
        """Explicitly configured provider entries by id (empty unless llm.providers is set)."""
        specs, problems = parse_providers(self.raw["llm"], str(self.get("github", "token_env", default="GITHUB_TOKEN")))
        if problems:
            raise ConfigError("; ".join(problems))
        return specs

    @property
    def routing_enabled(self) -> bool:
        return self.get("llm", "routing", "enabled", default=False) is True

    @property
    def reviewer_enabled(self) -> bool:
        return self.get("llm", "reviewer", "enabled", default=False) is True


DEFAULTS: dict[str, Any] = {
    "application": {"name": "repo-janitor", "timezone": "Asia/Kolkata"},
    "paths": {"state_dir": "state", "log_dir": "logs", "knowledge_dir": "knowledge"},
    "llm": {
        "provider": "gemini", "model": "", "temperature": 0.2, "max_tokens": 4000, "timeout": 90,
        "api_key_env": "GEMINI_API_KEY", "base_url": "", "max_retries": 3,
        "daily_request_budget": 40, "max_requests_per_run": 3, "max_input_chars": 24000,
        "allow_paid_models": False, "save_prompts": False,
        # Optional extensions, all inert by default. Existing single-provider settings above keep working unchanged.
        "providers": [],
        "routing": {"enabled": False, "order": [],
                    "fallback": {"on_service_unavailable": True, "on_temporary_rate_limit": True,
                                 "attempts_per_provider": 2, "max_total_attempts": 6,
                                 "rate_limit_cooldown_seconds": 60}},
        "reviewer": {"enabled": False, "providers": [], "max_tokens": 800, "max_diff_chars": 12000},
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
    problems += _validate_llm_extensions(s.raw["llm"], str(s.get("github", "token_env", default="GITHUB_TOKEN")))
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
