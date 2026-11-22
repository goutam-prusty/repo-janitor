"""Run allowlisted commands only. argv lists, no shell, scrubbed environment, hard timeout."""
from __future__ import annotations

import os
import shutil
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path

from .config import CommandSpec, FORBIDDEN_EXECUTABLES, RepoConfig
from .errors import SecurityError
from .paths import resolve_inside

_SAFE_ENV_KEYS = ("PATH", "HOME", "USERPROFILE", "LANG", "LC_ALL", "TMPDIR", "TEMP", "TMP", "SYSTEMROOT",
                  "COMSPEC", "PATHEXT", "VIRTUAL_ENV", "NODE_PATH", "GOPATH", "GOCACHE", "UV_CACHE_DIR")
MAX_OUTPUT_CHARS = 8000


@dataclass
class CommandResult:
    command_id: str
    argv: list[str]
    returncode: int
    duration_s: float
    output_tail: str
    timed_out: bool = False

    @property
    def ok(self) -> bool:
        return self.returncode == 0 and not self.timed_out


def scrubbed_env() -> dict[str, str]:
    """Pass through only harmless variables: tokens and API keys never reach child processes."""
    env = {k: os.environ[k] for k in _SAFE_ENV_KEYS if k in os.environ}
    env["CI"] = "1"
    env["GIT_TERMINAL_PROMPT"] = "0"
    return env


def resolve_command(repo: RepoConfig, command_id: str) -> CommandSpec:
    spec = repo.commands.get(command_id)
    if spec is None:
        raise SecurityError(f"command '{command_id}' is not in the allowlist for {repo.name}")
    if Path(spec.argv[0]).name.lower() in FORBIDDEN_EXECUTABLES:
        raise SecurityError("shell interpreters are not allowed")
    return spec


def expand_argv(argv: list[str], changed_files: list[str] | None) -> list[str]:
    """Replace the exact token {changed_files} with the (already policy-checked) changed paths."""
    out: list[str] = []
    for a in argv:
        if a == "{changed_files}":
            files = changed_files or []
            if not files:
                raise SecurityError("command needs {changed_files} but no files changed")
            for f in files:
                if f.startswith("-") or "\x00" in f:
                    raise SecurityError(f"unsafe changed file name: {f!r}")
            out.extend(files)
        elif "{changed_files}" in a:
            raise SecurityError("{changed_files} must be a standalone argument")
        else:
            out.append(a)
    return out


def run_command(repo: RepoConfig, repo_root: Path, command_id: str,
                changed_files: list[str] | None = None) -> CommandResult:
    spec = resolve_command(repo, command_id)
    argv = expand_argv(spec.argv, changed_files)
    cwd = Path(repo_root) if spec.cwd in (".", "") else resolve_inside(repo_root, spec.cwd.replace("\\", "/"))
    exe = shutil.which(argv[0], path=os.environ.get("PATH"))
    if exe is None:
        return CommandResult(command_id, argv, 127, 0.0, f"executable not found: {argv[0]}")
    start = time.monotonic()
    try:
        proc = subprocess.run([exe, *argv[1:]], cwd=cwd, env=scrubbed_env(), shell=False,
                              capture_output=True, text=True, timeout=spec.timeout, errors="replace")
        out = (proc.stdout or "") + (proc.stderr or "")
        return CommandResult(command_id, argv, proc.returncode, time.monotonic() - start,
                             out[-MAX_OUTPUT_CHARS:])
    except subprocess.TimeoutExpired as e:
        tail = ((e.stdout or b"").decode(errors="replace") if isinstance(e.stdout, bytes) else (e.stdout or ""))
        return CommandResult(command_id, argv, 124, time.monotonic() - start,
                             "timed out\n" + tail[-MAX_OUTPUT_CHARS:], timed_out=True)
