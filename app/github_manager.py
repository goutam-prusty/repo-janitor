"""Optional read-only GitHub API check that the configured fork really is a fork of the upstream.

Uses a fine-grained token from the environment. The token is never logged or sent anywhere but api.github.com.
"""
from __future__ import annotations

import json
import os
import urllib.error
import urllib.request

from .errors import ConfigError, SecurityError


def verify_fork(fork: str, upstream: str, token_env: str, timeout: int = 20) -> None:
    token = os.environ.get(token_env, "")
    if not token:
        raise ConfigError(f"environment variable {token_env} is not set (needed for github.verify_fork_via_api)")
    req = urllib.request.Request(f"https://api.github.com/repos/{fork}", headers={
        "Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28", "User-Agent": "repo-janitor"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            data = json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        raise SecurityError(f"GitHub API refused access to {fork} (HTTP {e.code})") from None
    except (urllib.error.URLError, TimeoutError):
        raise SecurityError("GitHub API unreachable; cannot verify fork") from None
    if not data.get("fork"):
        raise SecurityError(f"{fork} is not a fork")
    parent = (data.get("parent") or {}).get("full_name", "")
    if parent.lower() != upstream.lower():
        raise SecurityError(f"{fork} is a fork of {parent or 'unknown'}, expected {upstream}")
    if not (data.get("permissions") or {}).get("push"):
        raise SecurityError(f"token has no push access to {fork}")
