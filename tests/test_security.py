import os
import sys

import pytest

from app.command_runner import run_command, scrubbed_env
from app.config import CommandSpec, RepoConfig
from app.errors import SecurityError
from app.paths import check_editable, normalize_relative, resolve_inside
from app.secret_scanner import is_sensitive_filename, redact_known, scan_diff_added_lines, scan_text


@pytest.mark.parametrize("bad", ["../etc/passwd", "a/../../b", "/etc/passwd", "C:\\Windows\\x", "~/x", "a/b\x00c", "", "..", "a\\..\\..\\b"])
def test_path_traversal_and_absolute_paths_rejected(bad):
    with pytest.raises(SecurityError):
        normalize_relative(bad)


def test_normalize_cleans_dot_segments():
    assert normalize_relative("./src//calc.py") == "src/calc.py"


@pytest.mark.skipif(sys.platform == "win32", reason="symlinks need privileges on Windows")
def test_symlink_escape_rejected(tmp_path):
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "x.txt").write_text("x")
    repo = tmp_path / "repo"
    repo.mkdir()
    os.symlink(outside, repo / "link")
    with pytest.raises(SecurityError, match="symlink"):
        resolve_inside(repo, "link/x.txt")


@pytest.mark.parametrize("path", [".github/workflows/ci.yml", "LICENSE", "pkg/LICENSE.md", "web/package-lock.json", "uv.lock",
                                  "docker/Dockerfile", "backend/alembic/versions/1.py", ".env", "keys/server.pem",
                                  ".git/config", "a/migrations/001.sql", "SECURITY.md"])
def test_permanently_restricted_paths(path):
    with pytest.raises(SecurityError):
        check_editable(path, ["**"], [])


def test_restricted_beats_allowed_and_outside_allowed_rejected():
    with pytest.raises(SecurityError, match="restricted"):
        check_editable("src/vendor/x.py", ["src/**"], ["src/vendor/**"])
    with pytest.raises(SecurityError, match="allowed_paths"):
        check_editable("other/x.py", ["src/**"], [])
    check_editable("src/ok.py", ["src/**"], ["src/vendor/**"])


def test_ee_directories_blocked_via_double_star():
    with pytest.raises(SecurityError):
        check_editable("backend/ee/onyx/x.py", ["backend/**"], ["**/ee/**"])
    with pytest.raises(SecurityError):
        check_editable("web/src/app/ee/admin/page.tsx", ["web/**"], ["**/ee/**"])


def test_secret_patterns_detected():
    samples = ["token = ghp_" + "a" * 36, "AIza" + "B" * 35, "-----BEGIN RSA PRIVATE KEY-----",
               "AKIA" + "A" * 16, "password = 'supersecretvalue12345'", "postgres://user:hunter2pw@db.example.com/x",
               "github_pat_" + "x" * 50, "sk-" + "z" * 30]
    for s in samples:
        assert scan_text(s), s
    assert not scan_text("def add(a, b):\n    return a + b\n")


def test_diff_scan_only_looks_at_added_lines():
    diff = "--- a/x\n+++ b/x\n-key = 'ghp_" + "a" * 36 + "'\n+key = os.environ['K']\n"
    assert not scan_diff_added_lines(diff)
    assert scan_diff_added_lines("+++ b/x\n+key = 'ghp_" + "a" * 36 + "'\n")


def test_sensitive_filenames():
    for n in (".env", ".env.local", "a/id_rsa", "x.pem", "credentials.json"):
        assert is_sensitive_filename(n), n
    for n in (".env.example", "src/environment.py", "README.md"):
        assert not is_sensitive_filename(n), n


def test_redaction_removes_known_secret_values():
    out = redact_known("auth failed for supersecrettoken123 here", ["supersecrettoken123"])
    assert "supersecrettoken123" not in out


def _repo(commands):
    return RepoConfig("r", "", True, "me/r", "o/r", commands=commands)


def test_command_not_in_allowlist_refused(tmp_path):
    with pytest.raises(SecurityError, match="allowlist"):
        run_command(_repo({}), tmp_path, "rm_rf")


def test_environment_is_scrubbed_of_secrets(tmp_path, monkeypatch):
    monkeypatch.setenv("GITHUB_TOKEN", "ghp_" + "q" * 36)
    monkeypatch.setenv("GEMINI_API_KEY", "AIza" + "q" * 35)
    env = scrubbed_env()
    assert "GITHUB_TOKEN" not in env and "GEMINI_API_KEY" not in env
    spec = CommandSpec("show", [sys.executable, "-c", "import os;print('GITHUB_TOKEN' in os.environ, 'GEMINI_API_KEY' in os.environ)"])
    res = run_command(_repo({"show": spec}), tmp_path, "show")
    assert res.ok and res.output_tail.strip() == "False False"


def test_command_timeout_kills_process(tmp_path):
    spec = CommandSpec("slow", [sys.executable, "-c", "import time;time.sleep(30)"], timeout=1)
    res = run_command(_repo({"slow": spec}), tmp_path, "slow")
    assert res.timed_out and not res.ok


def test_missing_executable_reported_not_crashing(tmp_path):
    spec = CommandSpec("nope", ["definitely-not-a-real-binary-xyz"])
    res = run_command(_repo({"nope": spec}), tmp_path, "nope")
    assert res.returncode == 127


def test_command_cwd_cannot_escape(tmp_path):
    spec = CommandSpec("x", [sys.executable, "-c", "pass"], cwd="../..")
    with pytest.raises(SecurityError):
        run_command(_repo({"x": spec}), tmp_path, "x")
