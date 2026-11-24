"""Phase-2 integration helpers: minimal LLM ping, exposure audit, and command/path verification."""
from __future__ import annotations

import json
import os
import re
import shutil
import time
from dataclasses import dataclass
from pathlib import Path, PurePath, PurePosixPath, PureWindowsPath

from .config import RepoConfig, Settings
from .errors import JanitorError
from .git_manager import GitManager
from .knowledge_loader import load_knowledge
from .llm_client import LLMClient, UsageTracker
from .paths import glob_to_regex, matches_any
from .secret_scanner import is_sensitive_filename, scan_text
from .state import State

_SECRET_ENV_HINTS = ("TOKEN", "KEY", "SECRET", "PASSWORD", "PASSWD")


# ---------------------------------------------------------------- minimal LLM ping
def check_llm(settings: Settings) -> dict:
    """One real request, tiny prompt, no repository content, one attempt, counted in the daily budget."""
    cfg = dict(settings.raw["llm"])
    if settings.routing_enabled:           # ping only the primary configured provider; never a fallback
        spec = settings.provider_specs[cfg["routing"]["order"][0]]
        cfg.update(provider=spec.provider, model=spec.model, api_key_env=spec.api_key_env, base_url=spec.base_url)
    cfg["max_tokens"] = min(int(cfg["max_tokens"]), 64)
    cfg["max_retries"] = 1
    state = State(settings.state_dir)
    tracker = UsageTracker(state, int(cfg["daily_request_budget"]), 1)
    client = LLMClient(cfg, tracker)
    start = time.monotonic()
    res = client.complete('Reply with a JSON object only.', 'Return exactly {"status": "ok"}')
    return {"provider": cfg["provider"], "model": cfg["model"], "latency_s": round(time.monotonic() - start, 2),
            "prompt_tokens": res.prompt_tokens, "completion_tokens": res.completion_tokens,
            "reply": res.text.strip()[:120], "usage_today": tracker.summary()}


# ---------------------------------------------------------------- exposure audit
@dataclass
class Finding:
    where: str
    problem: str


def _secret_values(settings: Settings) -> dict[str, str]:
    names = {settings.get("llm", "api_key_env"), settings.get("github", "token_env")}
    names |= {spec.api_key_env for spec in settings.provider_specs.values()}
    names |= {k for k in os.environ if any(h in k.upper() for h in _SECRET_ENV_HINTS)}
    return {n: os.environ[n] for n in names if n and len(os.environ.get(n, "")) >= 8}


def audit_exposure(settings: Settings) -> tuple[list[Finding], dict]:
    """Search logs, run history, saved prompts and state for secrets; check what was sent to the LLM."""
    findings: list[Finding] = []
    secrets = _secret_values(settings)
    files = [p for p in settings.log_dir.rglob("*") if p.is_file()]
    state_file = settings.state_dir / "state.json"
    if state_file.is_file():
        files.append(state_file)
    for f in files:
        try:
            text = f.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        for name, val in secrets.items():
            if val in text:
                findings.append(Finding(str(f), f"contains the value of ${name}"))
        for hit in scan_text(text):
            findings.append(Finding(f"{f}:{hit.line}", f"secret-like string ({hit.kind})"))
    audit_file = settings.log_dir / "llm_audit.jsonl"
    requests = 0
    if audit_file.is_file():
        for line in audit_file.read_text(encoding="utf-8").splitlines():
            try:
                e = json.loads(line)
            except json.JSONDecodeError:
                findings.append(Finding(str(audit_file), "unparsable audit line"))
                continue
            requests += 1
            if e.get("secret_scan") != "clean":
                findings.append(Finding(str(audit_file), f"request {e.get('sha256', '')[:10]} had secret findings"))
            repo = next((r for r in settings.repositories if r.name == e.get("repository")), None)
            for fp in e.get("files_sent", []):
                if is_sensitive_filename(fp):
                    findings.append(Finding(str(audit_file), f"sensitive file sent to LLM: {fp}"))
                if repo and not matches_any(fp, list(repo.allowed_paths) + list(repo.readable_paths)):
                    findings.append(Finding(str(audit_file), f"file outside allowed_paths sent to LLM: {fp}"))
                if repo and matches_any(fp, repo.restricted_paths):
                    findings.append(Finding(str(audit_file), f"restricted file sent to LLM: {fp}"))
    return findings, {"files_scanned": len(files), "secret_values_checked": sorted(secrets), "llm_requests_audited": requests}


# ---------------------------------------------------------------- command / path verification
_PM = {"yarn", "npm", "pnpm", "bun"}
_NPM_BUILTIN = {"install", "ci", "test", "run", "exec", "add", "start", "x"}


_NODE_NAMES = {"node", "node.exe"}


def _as_pure_path(s: str) -> PurePath:
    """Interpret a string as a Windows path if it looks like one, so the shape check is platform independent."""
    if "\\" in s or re.match(r"^[A-Za-z]:", s):
        return PureWindowsPath(s)
    return PurePosixPath(s)


def _corepack_yarn(argv: list[str]) -> list[str] | None:
    """Recognise exactly: node[.exe] <absolute>/node_modules/corepack/dist/corepack.js yarn <args...>.

    Returns the equivalent plain Yarn argv (["yarn", <args...>]) or None. This is a shape check only: it does not
    touch the filesystem, and anything that deviates (relative entry point, other file name or directory layout,
    another package manager, an arbitrary Node script) is not recognised.
    """
    if len(argv) < 4 or Path(argv[0]).name.lower() not in _NODE_NAMES or argv[2] != "yarn":
        return None
    entry = _as_pure_path(argv[1])
    if not entry.is_absolute() or entry.name.lower() != "corepack.js":
        return None
    if entry.parent.name.lower() != "dist" or entry.parent.parent.name.lower() != "corepack":
        return None
    return ["yarn", *argv[3:]]


def _script_of(argv: list[str]) -> str | None:
    argv = _corepack_yarn(argv) or argv
    exe = Path(argv[0]).name.lower().removesuffix(".cmd").removesuffix(".exe")
    if exe not in _PM or len(argv) < 2:
        return None
    if argv[1] == "run" and len(argv) > 2:
        return argv[2]
    if argv[1] in ("test", "start") and exe in ("npm", "yarn"):
        return "test" if argv[1] == "test" else "start"
    return None if argv[1] in _NPM_BUILTIN else argv[1]


def verify_commands(repo: RepoConfig, settings: Settings) -> list[tuple[str, str, str]]:
    """Return (status, subject, detail) rows; status is OK / WARN / FAIL."""
    rows: list[tuple[str, str, str]] = []
    root = Path(repo.path).expanduser()
    if not root.is_dir():
        return [("FAIL", "path", f"{repo.path!r} does not exist")]
    git = GitManager(root)
    tracked = git.out("ls-files").splitlines() if git.is_repo() else []
    for cid, spec in repo.commands.items():
        argv = [a for a in spec.argv if a != "{changed_files}"]
        cwd = root if spec.cwd in (".", "") else root / spec.cwd
        label = f"command {cid}: {' '.join(spec.argv)}"
        if not cwd.is_dir():
            rows.append(("FAIL", label, f"cwd {spec.cwd!r} not found"))
            continue
        if shutil.which(argv[0]) is None:
            rows.append(("FAIL", label, f"executable '{argv[0]}' not on PATH"))
            continue
        corepack = _corepack_yarn(argv)
        if corepack is not None and not Path(argv[1]).is_file():
            rows.append(("FAIL", label, f"corepack entry point not found: {argv[1]}"))
            continue
        script = _script_of(argv)
        pkg = cwd / "package.json"
        if script and pkg.is_file():
            scripts = json.loads(pkg.read_text(encoding="utf-8")).get("scripts", {})
            if script in scripts:
                rows.append(("OK", label, f"script '{script}' = {scripts[script][:70]}"))
            elif (corepack or argv)[0] in ("yarn", "npm") and script == "test":
                rows.append(("WARN", label, "no 'test' script in package.json"))
            else:
                rows.append(("FAIL", label, f"no script '{script}' in {pkg.relative_to(root)}"))
        elif Path(argv[0]).name == "make" and len(argv) > 1:
            mk = cwd / "Makefile"
            ok = mk.is_file() and re.search(rf"^{re.escape(argv[1])}\s*:", mk.read_text(errors="replace"), re.M)
            rows.append(("OK" if ok else "FAIL", label, f"make target '{argv[1]}' {'found' if ok else 'not found'}"))
        else:
            missing = [a for a in argv[1:] if re.search(r"\.(py|sh|js|mjs)$", a) and not (cwd / a).exists()]
            rows.append(("FAIL" if missing else "OK", label, f"missing file {missing[0]}" if missing else "executable found"))
    for g in repo.allowed_paths:
        n = sum(1 for f in tracked if glob_to_regex(g).match(f))
        rows.append(("OK" if n else "WARN", f"allowed_paths {g}", f"{n} tracked files match" if n else "matches no tracked file"))
    for g in repo.restricted_paths:
        n = sum(1 for f in tracked if glob_to_regex(g).match(f))
        rows.append(("OK" if n else "WARN", f"restricted_paths {g}", f"{n} tracked files covered" if n else "covers no tracked file"))
    try:
        k = load_knowledge(settings.knowledge_dir, repo.knowledge_dir)
        for g in k.restricted_globs:
            n = sum(1 for f in tracked if glob_to_regex(g).match(f))
            if n == 0 and "**" not in g and "*" not in g:
                rows.append(("WARN", f"knowledge restricted path {g}", "does not exist in this clone"))
        rows.append(("OK", "knowledge", f"{len(k.restricted_globs)} restricted globs, {len(k.verified_globs)} verified globs"))
    except FileNotFoundError as e:
        rows.append(("FAIL", "knowledge", str(e)))
    return rows
