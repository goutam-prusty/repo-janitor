import json
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

from app.config import load_settings
from app.knowledge_loader import GLOBAL_FILES, PROJECT_FILES
from app.llm_client import LLMResult
from app.logger import RunHistory
from app.runner import Runner
from app.state import State

FORK = "me/dummy"
UPSTREAM = "orig/dummy"


def sh(*args, cwd=None):
    return subprocess.run(args, cwd=cwd, check=True, capture_output=True, text=True).stdout.strip()


class FakeLLM:
    def __init__(self, *responses):
        self.responses = list(responses)
        self.calls = []

    def complete(self, system, prompt):
        self.calls.append((system, prompt))
        text = self.responses.pop(0)
        if not isinstance(text, str):
            text = json.dumps(text)
        return LLMResult(text, 100, 50)


@pytest.fixture
def env(tmp_path, monkeypatch):
    """A full sandbox: bare 'fork', working clone whose origin LOOKS like github, config, knowledge."""
    bare = tmp_path / "fork.git"
    sh("git", "init", "--bare", "-b", "main", str(bare))
    work = tmp_path / "dummy"
    sh("git", "init", "-b", "main", str(work))
    for k, v in (("user.name", "Human"), ("user.email", "human@example.com"), ("commit.gpgsign", "false")):
        sh("git", "config", k, v, cwd=work)
    (work / "src").mkdir()
    (work / "src" / "calc.py").write_text(
        "def average(values):\n    return sum(values) / len(values)\n\n\n"
        "def clamp(x, lo, hi):\n    # TODO: validate that lo <= hi before clamping\n    return max(lo, min(x, hi))\n")
    (work / "tests").mkdir()
    (work / "tests" / "test_calc.py").write_text(
        "import sys, pathlib\nsys.path.insert(0, str(pathlib.Path(__file__).parent.parent / 'src'))\n"
        "from calc import average\n\n\ndef test_average():\n    assert average([1, 3]) == 2\n")
    (work / "docs").mkdir()
    (work / "docs" / "guide.md").write_text("# Guide\n\nRun `pytest -q` to test.\n")
    (work / "LICENSE").write_text("MIT License\n")
    (work / ".github").mkdir()
    (work / ".github" / "ci.yml").write_text("name: ci\n")
    (work / ".gitignore").write_text("__pycache__/\n.pytest_cache/\n")
    sh("git", "add", "-A", cwd=work)
    sh("git", "commit", "-m", "init", cwd=work)
    # Remote URLs look like github.com; insteadOf redirects the actual transport to the local bare repo.
    sh("git", "remote", "add", "origin", f"https://github.com/{FORK}.git", cwd=work)
    sh("git", "remote", "add", "upstream", f"https://github.com/{UPSTREAM}.git", cwd=work)
    sh("git", "config", f"url.{bare.as_posix()}.insteadOf", f"https://github.com/{FORK}.git", cwd=work)
    sh("git", "push", "origin", "main", cwd=work)
    # TEST-ONLY: tolerate exactly this throw-away local transport; production leaves the allow-list empty.
    from app.git_manager import GitManager
    monkeypatch.setattr(GitManager, "TEST_ONLY_EFFECTIVE_URL_ALLOWLIST", (bare.as_posix(),))

    kdir = tmp_path / "root" / "knowledge"
    (kdir / "global").mkdir(parents=True)
    for f in GLOBAL_FILES:
        (kdir / "global" / f).write_text(f"# {f}\nglobal rule text\n")
    pdir = kdir / "projects" / "dummy"
    pdir.mkdir(parents=True)
    for f in PROJECT_FILES:
        (pdir / f).write_text(f"# {f}\nproject text\n")
    (pdir / "RESTRICTED_AREAS.md").write_text(
        "# Restricted\n## RESTRICTED_PATH_GLOBS\n```\nsrc/secret_area/**\n**/ee/**\n```\n"
        "## VERIFIED_COMMUNITY_PATH_GLOBS\n```\nsrc/**\ndocs/**\n```\n")

    cfgdir = tmp_path / "root" / "config"
    cfgdir.mkdir(parents=True)
    settings = {
        "paths": {"state_dir": str(tmp_path / "state"), "log_dir": str(tmp_path / "logs"), "knowledge_dir": str(kdir)},
        "llm": {"provider": "openai_compatible", "model": "fake", "base_url": "http://localhost:1"},
        "execution": {"mode": "dry_run", "max_tasks_per_day": 5},
        "scheduler": {"enabled": True},
        "git": {"automatic_commit": True, "automatic_push": True},
    }
    repos = {"repositories": [{
        "name": "dummy", "path": str(work), "enabled": True, "fork": FORK, "upstream": UPSTREAM,
        "knowledge_dir": "dummy", "allowed_paths": ["src/**", "tests/**", "docs/**"],
        "restricted_paths": ["src/vendor/**"],
        "commands": {"pytest": {"argv": [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider"], "cwd": ".", "timeout": 120}},
        "test_commands": ["pytest"],
    }]}
    (cfgdir / "settings.yaml").write_text(yaml.safe_dump(settings))
    (cfgdir / "repositories.yaml").write_text(yaml.safe_dump(repos))
    s = load_settings(cfgdir / "settings.yaml")
    state = State(s.state_dir)
    history = RunHistory(s.log_dir)

    class Env:
        pass
    e = Env()
    e.tmp, e.work, e.bare, e.settings, e.state, e.history, e.cfgdir = tmp_path, work, bare, s, state, history, cfgdir
    e.runner = lambda llm, approve=None: Runner(s, state, history, llm=llm, approve=approve, echo=lambda *_: None)
    e.confirm_push = lambda: state.update(confirmed_pushes={"dummy": {"fork": FORK}})
    return e


def good_proposal(**over):
    p = {
        "decision": "propose", "task": "Validate clamp bounds",
        "rationale": "clamp silently returns a wrong value when lo > hi; the TODO asks for validation.",
        "relevant_files": ["src/calc.py"], "expected_behavior": "clamp raises ValueError when lo > hi",
        "edits": [{"path": "src/calc.py", "action": "replace",
                   "search": "    # TODO: validate that lo <= hi before clamping\n    return max(lo, min(x, hi))\n",
                   "replace": "    if lo > hi:\n        raise ValueError('lo must be <= hi')\n    return max(lo, min(x, hi))\n"}],
        "tests_to_run": ["pytest"], "risks": "Callers passing swapped bounds will now get an error.",
        "commit_message": "fix: reject clamp bounds where lo exceeds hi",
    }
    p.update(over)
    return p


@pytest.fixture(autouse=True)
def _close_janitor_log_handlers():
    """app.main.setup_logging() attaches a StreamHandler bound to pytest's *captured* stderr plus a file handler.
    Left attached they outlive the test: pytest closes the capture stream at shutdown and logging then reports
    'ValueError: I/O operation on closed file', and on Windows an open log file blocks tmp-dir cleanup."""
    yield
    import logging
    lg = logging.getLogger("repo_janitor")
    for h in list(lg.handlers):
        lg.removeHandler(h)
        h.close()
