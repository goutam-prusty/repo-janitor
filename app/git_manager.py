"""Thin, strict wrapper around the git CLI. argv lists only; no force, no deletes, no upstream pushes."""
from __future__ import annotations

import os
import re
import subprocess
from dataclasses import dataclass
from pathlib import Path

from .errors import JanitorError, SecurityError

_GH_URL = re.compile(
    r"^(?:https://(?:[^@/\s]+@)?github\.com/|ssh://git@github\.com/|git@github\.com:)"
    r"(?P<owner>[A-Za-z0-9_.-]+)/(?P<name>[A-Za-z0-9_.-]+?)(?:\.git)?/?$"
)
BRANCH_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._/-]{0,120}$")


def parse_github_url(url: str) -> tuple[str, str]:
    m = _GH_URL.match(url.strip())
    if not m:
        raise SecurityError(f"remote URL is not a recognised github.com URL: {url!r}")
    return m["owner"], m["name"]


@dataclass
class Identity:
    name: str
    email: str


class GitManager:
    def __init__(self, repo_root: Path, timeout: int = 120):
        self.root = Path(repo_root)
        self.timeout = timeout

    # ---- plumbing -----------------------------------------------------
    def _env(self) -> dict[str, str]:
        env = dict(os.environ)  # git itself needs the user's credential helper / ssh agent
        env["GIT_TERMINAL_PROMPT"] = "0"
        env["LC_ALL"] = "C"
        return env

    def run(self, *args: str, check: bool = True, extra_env: dict[str, str] | None = None) -> subprocess.CompletedProcess:
        env = self._env()
        env.update(extra_env or {})
        proc = subprocess.run(["git", *args], cwd=self.root, env=env, capture_output=True, text=True,
                              timeout=self.timeout, errors="replace")
        if check and proc.returncode != 0:
            raise subprocess.CalledProcessError(proc.returncode, ["git", *args], proc.stdout, proc.stderr)
        return proc

    def out(self, *args: str) -> str:
        return self.run(*args).stdout.strip()

    # ---- inspection ---------------------------------------------------
    def is_repo(self) -> bool:
        p = self.run("rev-parse", "--is-inside-work-tree", check=False)
        return p.returncode == 0 and p.stdout.strip() == "true"

    def toplevel(self) -> Path:
        return Path(self.out("rev-parse", "--show-toplevel")).resolve()

    def current_branch(self) -> str:
        p = self.run("symbolic-ref", "--short", "-q", "HEAD", check=False)
        return p.stdout.strip()  # "" when detached

    def head(self) -> str:
        return self.out("rev-parse", "HEAD")

    def status_porcelain(self) -> list[str]:
        return [ln for ln in self.run("status", "--porcelain", "--untracked-files=all").stdout.splitlines() if ln]

    def is_clean(self) -> bool:
        return not self.status_porcelain()

    def raw_remote_url(self, remote: str) -> str | None:
        """Read the configured URL without insteadOf rewriting."""
        p = self.run("config", "--get", f"remote.{remote}.url", check=False)
        return p.stdout.strip() or None

    def raw_push_url(self, remote: str) -> str | None:
        p = self.run("config", "--get-all", f"remote.{remote}.pushurl", check=False)
        vals = [v for v in p.stdout.splitlines() if v]
        return vals[0] if vals else None

    def remotes(self) -> list[str]:
        return self.run("remote").stdout.split()

    def diff(self, staged: bool = False) -> str:
        args = ["diff", "--no-color", "--no-ext-diff"]
        if staged:
            args.append("--cached")
        return self.out_raw(*args)

    def out_raw(self, *args: str) -> str:
        return self.run(*args).stdout

    def numstat(self) -> tuple[int, int, list[str]]:
        """(added, deleted, files) for the working tree including new, untracked files."""
        self.run("add", "--intent-to-add", "--all")
        rows = self.run("diff", "--numstat").stdout.splitlines()
        added = deleted = 0
        files: list[str] = []
        for r in rows:
            a, d, f = r.split("\t", 2)
            if a == "-" or d == "-":
                raise SecurityError(f"binary change detected in {f}")
            added += int(a)
            deleted += int(d)
            files.append(f)
        return added, deleted, files

    # ---- verification (run before every commit/push) -------------------
    def verify_remotes(self, fork: str, upstream: str, remote: str = "origin", upstream_remote: str = "upstream") -> None:
        url = self.raw_remote_url(remote)
        if not url:
            raise SecurityError(f"remote '{remote}' is not configured")
        owner, name = parse_github_url(url)
        if f"{owner}/{name}".lower() != fork.lower():
            raise SecurityError(f"origin is {owner}/{name}, expected the authorised fork {fork}")
        if f"{owner}/{name}".lower() == upstream.lower():
            raise SecurityError("origin points at the upstream repository")
        push_url = self.raw_push_url(remote)
        if push_url:
            po, pn = parse_github_url(push_url)
            if f"{po}/{pn}".lower() != fork.lower():
                raise SecurityError(f"pushurl is {po}/{pn}, expected {fork}")
        if upstream_remote in self.remotes():
            uurl = self.raw_remote_url(upstream_remote)
            if uurl:
                uo, un = parse_github_url(uurl)
                if f"{uo}/{un}".lower() != upstream.lower():
                    raise SecurityError(f"upstream remote is {uo}/{un}, expected {upstream}")

    # ---- mutation -----------------------------------------------------
    def create_branch(self, name: str) -> None:
        if not BRANCH_RE.match(name) or ".." in name or name.endswith((".", ".lock", "/")):
            raise SecurityError(f"unsafe branch name: {name!r}")
        self.run("checkout", "-b", name)

    def checkout(self, name: str) -> None:
        self.run("checkout", name)

    def stage(self, files: list[str]) -> None:
        self.run("add", "--", *files)

    def commit(self, message: str, identity: Identity, trailer: str = "") -> str:
        if trailer:
            message = f"{message.rstrip()}\n\n{trailer}"
        env = {"GIT_AUTHOR_NAME": identity.name, "GIT_AUTHOR_EMAIL": identity.email,
               "GIT_COMMITTER_NAME": identity.name, "GIT_COMMITTER_EMAIL": identity.email}
        self.run("commit", "-m", message, extra_env=env)
        return self.head()

    def push_branch(self, branch: str, fork: str, upstream: str, prefix: str, default_branch: str,
                    remote: str = "origin", upstream_remote: str = "upstream") -> str:
        """Push exactly one new branch with an explicit refspec. Never forced, never to upstream."""
        self.verify_remotes(fork, upstream, remote, upstream_remote)
        if remote == upstream_remote:
            raise SecurityError("refusing to push to the upstream remote")
        if not branch.startswith(prefix) or branch == default_branch or not BRANCH_RE.match(branch):
            raise SecurityError(f"refusing to push branch {branch!r} (must start with {prefix!r})")
        if self.current_branch() != branch:
            raise SecurityError("current branch differs from the branch being pushed")
        refspec = f"refs/heads/{branch}:refs/heads/{branch}"  # no '+', so non-fast-forward is rejected
        proc = self.run("push", "--porcelain", remote, refspec, check=False)
        if proc.returncode != 0:
            raise JanitorError(f"push failed: {(proc.stderr or proc.stdout).strip()[-400:]}")
        return "pushed"
