"""Regression tests for the Phase 2 preflight findings H1, H2, M1, M2, M3 (scratch scenarios S1-S4) and L4."""
import stat
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

from app.config import load_settings
from app.errors import SecurityError
from app.git_manager import GitManager
from app.knowledge_loader import load_knowledge
from app.paths import check_editable, check_readable
from app.runner import Runner
from tests.conftest import FORK, UPSTREAM, FakeLLM, good_proposal, sh

ROOT = Path(__file__).resolve().parent.parent
SECRETS = {"GEMINI_API_KEY": "AIza" + "S" * 35, "GITHUB_TOKEN": "ghp_" + "T" * 36, "MY_SERVICE_TOKEN": "tok_" + "U" * 30}


def _hook(env, name, body):
    """Install a git hook portably. Git runs hooks with a POSIX sh (on Windows: Git for Windows' bundled sh), so the script
    must use LF line endings (CRLF makes `exit 0\r` / file names carry a stray CR) and must never embed a native Windows
    path (in sh, the backslashes of C:\\Users\\... are escape characters and the redirect lands in a mangled file name).
    Hooks therefore write to a path RELATIVE to the working directory (git runs them from the work-tree root)."""
    h = env.work / ".git" / "hooks" / name
    h.write_bytes(("#!/bin/sh\n" + body).replace("\r\n", "\n").encode("utf-8"))
    h.chmod(h.stat().st_mode | stat.S_IEXEC)
    return h


def _env_dumping_hook(env, name):
    """A hook that records that it ran plus its whole environment, in .git/hooks/<name>.out (relative path, see _hook)."""
    _hook(env, name, f"{{ echo HOOK_RAN; env; }} > .git/hooks/{name}.out\nexit 0\n")
    return env.work / ".git" / "hooks" / f"{name}.out"


def _assisted(env):
    env.confirm_push()
    return env.runner(FakeLLM(good_proposal()), lambda d, i: True).run_once(mode="assisted")


# ---- H1 / S1: a dry run must not consume the task ---------------------------------------------------
def test_S1_dry_run_then_assisted_runs_the_same_task(env):
    r1 = env.runner(FakeLLM(good_proposal())).run_once(mode="dry_run")
    assert r1["outcome"].startswith("dry_run")
    assert "dummy" not in env.state.load().get("tasks", {})          # nothing recorded as an attempt
    llm2 = FakeLLM(good_proposal())
    r2 = env.runner(llm2, lambda d, i: True).run_once(mode="assisted")
    assert len(llm2.calls) == 1 and r2["outcome"].startswith("committed"), r2


def test_repeated_dry_runs_pick_the_same_task(env):
    for _ in range(2):
        llm = FakeLLM(good_proposal())
        assert env.runner(llm).run_once(mode="dry_run")["outcome"].startswith("dry_run") and len(llm.calls) == 1


def test_failed_dry_run_is_remembered_only_by_dry_runs(env):
    assert env.runner(FakeLLM("not json")).run_once(mode="dry_run")["outcome"] == "rejected"
    assert env.runner(FakeLLM(good_proposal())).run_once(mode="dry_run")["outcome"] == "skipped: no valid task"
    llm = FakeLLM(good_proposal())                                   # but an assisted run is not blocked
    assert env.runner(llm, lambda d, i: True).run_once(mode="assisted")["outcome"].startswith("committed")
    assert len(llm.calls) == 1


# ---- H2: AnythingLLM restrictions enforced by code ---------------------------------------------------
def _anything_cfg():
    s = load_settings(ROOT / "config" / "settings.example.yaml", ROOT / "config" / "repositories.example.yaml")
    repo = next(r for r in s.repositories if r.name == "anythingllm")
    know = load_knowledge(ROOT / "knowledge", repo.knowledge_dir)
    return repo, list(repo.restricted_paths) + list(know.restricted_globs), know


@pytest.mark.parametrize("rel", ["server/endpoints/admin.js", "server/endpoints/system.js", "server/endpoints/invite.js",
                                 "server/utils/helpers/updateENV.js", "server/models/user.js", "server/utils/middleware/validatedRequest.js",
                                 "server/endpoints/embed/index.js", "server/endpoints/embedManagement.js"])
def test_anythingllm_sensitive_files_are_refused_for_edit_and_read(rel):
    repo, restricted, _ = _anything_cfg()
    with pytest.raises(SecurityError):
        check_editable(rel, repo.allowed_paths, restricted)
    with pytest.raises(SecurityError):
        check_readable(rel, repo.allowed_paths, restricted, repo.readable_paths)


@pytest.mark.parametrize("rel", ["server/endpoints/admin.js", "server/utils/helpers/updateENV.js", "server/utils/helpers/numbers.js",
                                 "server/endpoints/workspaces.js", "collector/utils/constants.js"])
def test_anythingllm_phase2_writes_only_under_server_tests(rel):
    repo, restricted, _ = _anything_cfg()
    with pytest.raises(SecurityError):
        check_editable(rel, repo.allowed_paths, restricted)


def test_anythingllm_phase2_scope_and_task_flow():
    repo, restricted, know = _anything_cfg()
    assert repo.allowed_paths == ["server/__tests__/**"] and repo.scan_todos is False
    check_editable("server/__tests__/utils/helpers/numbers.test.js", repo.allowed_paths, restricted)
    for f in repo.tasks[0].files:                                    # every context file of the task is readable
        check_readable(f, repo.allowed_paths, restricted, repo.readable_paths)
    assert len(know.restricted_globs) >= 20


def test_readable_paths_are_read_only_and_restricted_still_wins():
    check_readable("src/lib.py", ["tests/**"], [], ["src/lib.py"])
    with pytest.raises(SecurityError):
        check_editable("src/lib.py", ["tests/**"], [])
    with pytest.raises(SecurityError):
        check_readable("src/lib.py", ["tests/**"], ["src/**"], ["src/lib.py"])
    with pytest.raises(SecurityError):
        check_readable(".github/ci.yml", ["tests/**"], [], ["**"])
    with pytest.raises(SecurityError):
        check_readable("config/.env", ["tests/**"], [], ["**"])


def test_runner_reads_readable_but_cannot_edit_it(env):
    repos = yaml.safe_load((env.cfgdir / "repositories.yaml").read_text())
    r = repos["repositories"][0]
    r.update(allowed_paths=["tests/**"], readable_paths=["src/calc.py"], scan_todos=False,
             tasks=[{"id": "t1", "title": "t", "description": "d", "files": ["src/calc.py"]}])
    (env.cfgdir / "repositories.yaml").write_text(yaml.safe_dump(repos))
    s = load_settings(env.cfgdir / "settings.yaml")
    llm = FakeLLM(good_proposal())                                   # proposes editing src/calc.py: must be rejected
    rec = Runner(s, env.state, env.history, llm=llm, echo=lambda *_: None).run_once(mode="dry_run")
    assert len(llm.calls) == 1 and "def clamp" in llm.calls[0][1]    # it WAS sent as read-only context
    assert rec["outcome"] == "rejected" and sh("git", "status", "--porcelain", cwd=env.work) == ""


# ---- M1 / S2: effective push URL --------------------------------------------------------------------
@pytest.fixture
def strict(monkeypatch):
    monkeypatch.setattr(GitManager, "TEST_ONLY_EFFECTIVE_URL_ALLOWLIST", ())


def _unset_test_rewrite(env):
    sh("git", "config", "--unset-all", f"url.{env.bare.as_posix()}.insteadOf", cwd=env.work)


def test_S2_insteadof_to_upstream_is_refused(env, strict):
    _unset_test_rewrite(env)
    sh("git", "config", f"url.https://github.com/{UPSTREAM}.git.insteadOf", f"https://github.com/{FORK}.git", cwd=env.work)
    g = GitManager(env.work)
    assert g.raw_remote_url("origin") == f"https://github.com/{FORK}.git"      # the old check saw nothing wrong
    with pytest.raises(SecurityError, match="effective push URL"):
        g.verify_remotes(FORK, UPSTREAM)


def test_pushinsteadof_and_pushurl_rewrites_are_refused(env, strict):
    _unset_test_rewrite(env)
    sh("git", "config", f"url.https://github.com/{UPSTREAM}.git.pushInsteadOf", f"https://github.com/{FORK}.git", cwd=env.work)
    with pytest.raises(SecurityError):
        GitManager(env.work).verify_remotes(FORK, UPSTREAM)


def test_rewrite_to_non_github_transport_is_refused_without_the_test_allowance(env, strict):
    with pytest.raises(SecurityError, match="not a github.com URL"):         # fixture rewrites to a local path
        GitManager(env.work).verify_remotes(FORK, UPSTREAM)


def test_allowance_is_exact_match_only(env, monkeypatch):
    monkeypatch.setattr(GitManager, "TEST_ONLY_EFFECTIVE_URL_ALLOWLIST", ("/some/other/path.git",))
    with pytest.raises(SecurityError):
        GitManager(env.work).verify_remotes(FORK, UPSTREAM)


def test_legitimate_ssh_rewrite_of_the_fork_is_accepted(env, strict):
    _unset_test_rewrite(env)
    sh("git", "config", "url.git@github.com:.insteadOf", "https://github.com/", cwd=env.work)
    GitManager(env.work).verify_remotes(FORK, UPSTREAM)


def test_runner_refuses_to_commit_when_rewrite_points_at_upstream(env, strict):
    _unset_test_rewrite(env)
    sh("git", "config", f"url.https://github.com/{UPSTREAM}.git.insteadOf", f"https://github.com/{FORK}.git", cwd=env.work)
    rec = _assisted(env)
    assert rec["outcome"] == "security_stop" and "commit" not in rec and env.state.stop_file.exists()
    assert sh("git", "branch", "--list", "repo-janitor/*", cwd=env.work) == ""


def test_allowlist_is_empty_in_production_code():
    out = subprocess.run([sys.executable, "-c", "from app.git_manager import GitManager as G; print(G.TEST_ONLY_EFFECTIVE_URL_ALLOWLIST)"],
                         cwd=ROOT, capture_output=True, text=True).stdout.strip()
    assert out == "()"
    assert "TEST_ONLY_EFFECTIVE_URL_ALLOWLIST" not in "".join(p.read_text() for p in (ROOT / "app").glob("*.py")
                                                              if p.name != "git_manager.py")


# ---- M2 / S3: scrubbed environment for git and hooks -------------------------------------------------
def test_git_env_has_no_secrets(monkeypatch):
    for k, v in SECRETS.items():
        monkeypatch.setenv(k, v)
    monkeypatch.setenv("SSH_AUTH_SOCK", "/tmp/agent.sock")
    e = GitManager(Path("."))._env()
    assert not set(SECRETS) & set(e) and e["SSH_AUTH_SOCK"] == "/tmp/agent.sock" and "PATH" in e


def test_S3_commit_and_push_hooks_do_not_see_secrets(env, monkeypatch):
    for k, v in SECRETS.items():
        monkeypatch.setenv(k, v)
    outs = {name: _env_dumping_hook(env, name) for name in ("pre-commit", "pre-push")}
    rec = _assisted(env)
    assert rec["outcome"] == "committed and pushed", rec
    for name, out in outs.items():
        # Positive control first: the hook must really have run, otherwise "no secrets seen" proves nothing.
        assert out.exists(), f"{name} hook did not run or could not write {out}"
        seen = out.read_text(errors="replace")
        assert seen.startswith("HOOK_RAN") and "PATH=" in seen, (name, seen[:200])
        for k, v in SECRETS.items():
            assert k not in seen and v not in seen, f"{name} hook saw {k}"


# ---- M3 / S4: failure handling ------------------------------------------------------------------------
def _clean_and_back_on_main(env):
    assert sh("git", "status", "--porcelain", cwd=env.work) == ""
    assert sh("git", "branch", "--show-current", cwd=env.work) == "main"
    assert sh("git", "branch", "--list", "repo-janitor/*", cwd=env.work) == ""
    assert not env.state.lock_file.exists()


def test_S4_failing_commit_hook_is_recorded_not_raised(env, monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", SECRETS["GEMINI_API_KEY"])
    _hook(env, "pre-commit", "echo 'hook says no' >&2\nexit 1\n")
    before = sh("git", "rev-parse", "HEAD", cwd=env.work)
    rec = _assisted(env)                                              # must not raise
    assert rec["outcome"] == "error" and "commit failed" in rec["error"] and "commit" not in rec
    assert env.history.recent(1)[0]["outcome"] == "error"             # history row written
    _clean_and_back_on_main(env)
    assert sh("git", "rev-parse", "HEAD", cwd=env.work) == before
    assert "raise ValueError" not in (env.work / "src" / "calc.py").read_text()       # patch rolled back
    assert "dummy" not in env.state.load().get("tasks", {})           # environmental failure: task not consumed
    assert sh("git", "ls-remote", "origin", cwd=env.work).count("repo-janitor") == 0


def test_failing_hook_that_prints_a_secret_is_redacted_in_history(env, monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", SECRETS["GEMINI_API_KEY"])
    _hook(env, "pre-commit", f"echo leaked {SECRETS['GEMINI_API_KEY']} >&2\nexit 1\n")
    rec = _assisted(env)
    assert rec["outcome"] == "error"
    raw = (env.settings.log_dir / "run_history.jsonl").read_text() if (env.settings.log_dir / "run_history.jsonl").exists() else \
        "".join(p.read_text() for p in env.settings.log_dir.glob("*.jsonl"))
    assert raw and SECRETS["GEMINI_API_KEY"] not in raw


def test_existing_branch_is_reported_and_never_touched(env):
    first = _assisted(env)
    assert first["outcome"] == "committed and pushed"
    branch, tip = first["branch"], sh("git", "rev-parse", first["branch"], cwd=env.work)
    env.state.update(tasks={})                                        # force the same task and the same branch name
    rec = env.runner(FakeLLM(good_proposal()), lambda d, i: True).run_once(mode="assisted")
    assert rec["outcome"] == "error" and "already exists" in rec["error"]
    assert sh("git", "rev-parse", branch, cwd=env.work) == tip        # pre-existing branch intact
    assert sh("git", "status", "--porcelain", cwd=env.work) == ""


def test_push_failure_is_an_error_and_keeps_the_local_commit(env):
    hook = env.bare / "hooks" / "pre-receive"
    hook.write_bytes(b"#!/bin/sh\necho rejected >&2\nexit 1\n")      # LF only, see _hook
    hook.chmod(hook.stat().st_mode | stat.S_IEXEC)
    rec = _assisted(env)
    assert rec["outcome"] == "error" and "push failed" in rec["error"] and rec.get("commit")
    assert "pushed" not in str(rec.get("push", "")) and "dummy" not in env.state.load().get("tasks", {})
    assert sh("git", "branch", "--list", "repo-janitor/*", cwd=env.work)         # the commit is not thrown away
    assert sh("git", "branch", "--show-current", cwd=env.work) == "main"
    assert sh("git", "ls-remote", "origin", cwd=env.work).count("repo-janitor") == 0


# ---- L4: probe script --------------------------------------------------------------------------------
@pytest.mark.parametrize("args,code", [([], 0), (["-h"], 0), (["only-one"], 2), (["cfg.yaml", "bogus"], 2)])
def test_probe_prints_usage_instead_of_a_traceback(args, code):
    p = subprocess.run([sys.executable, str(ROOT / "scripts" / "phase2_scheduler_probe.py"), *args], capture_output=True, text=True)
    assert p.returncode == code and "Usage:" in p.stdout and "Traceback" not in p.stderr


# ---- AnythingLLM SQLConnectors glob (verified location in a clone at 472b1e3) --------------------------------
SQL_DIR = "server/utils/agents/aibitat/plugins/sql-agent/SQLConnectors"


@pytest.mark.parametrize("rel", [f"{SQL_DIR}/{f}" for f in ("MSSQL.js", "MySQL.js", "Postgresql.js", "index.js", "utils.js")])
def test_sql_connector_files_are_rejected_for_edit_and_read(rel):
    repo, restricted, know = _anything_cfg()
    for globs in (repo.restricted_paths, list(know.restricted_globs)):   # BOTH sources must independently block it
        with pytest.raises(SecurityError, match="restricted area"):
            check_editable(rel, ["**"], list(globs))
    with pytest.raises(SecurityError):
        check_editable(rel, repo.allowed_paths, restricted)
    with pytest.raises(SecurityError):
        check_readable(rel, repo.allowed_paths, restricted, repo.readable_paths)


def test_sql_connector_glob_is_narrow_and_old_pattern_is_gone():
    repo, _, know = _anything_cfg()
    for globs in (repo.restricted_paths, list(know.restricted_globs)):
        assert f"{SQL_DIR}/**" in globs and "server/utils/SQLConnectors/**" not in globs
        assert "**/SQLConnectors/**" not in globs                        # not broadened to the test directory
        assert "server/utils/agents/**" in globs and "server/utils/MCP/**" in globs   # nothing removed


def test_sql_connector_test_dir_stays_allowed_and_sources_stay_read_only():
    repo, restricted, _ = _anything_cfg()
    check_editable("server/__tests__/utils/SQLConnectors/connectionParser.test.js", repo.allowed_paths, restricted)
    check_editable("server/__tests__/utils/helpers/numbers.test.js", repo.allowed_paths, restricted)
    with pytest.raises(SecurityError):                                   # source files stay non-editable
        check_editable("server/utils/helpers/numbers.js", repo.allowed_paths, restricted)
    check_readable("server/utils/helpers/numbers.js", repo.allowed_paths, restricted, repo.readable_paths)


def test_template_restricted_globs_all_match_real_paths():
    """Every `server/` glob in the AnythingLLM template/knowledge block matches a file of the verified server/collector tree
    (a path listing only, no contents), so a wrong path like the old SQLConnectors one cannot go unnoticed again."""
    tree = ROOT / "tests" / "data" / "anythingllm_tree_472b1e3.txt"
    files = tree.read_text().split()
    repo, _, know = _anything_cfg()
    from app.paths import matches_any
    empty = {g for g in list(repo.restricted_paths) + list(know.restricted_globs) if g.startswith("server/") and not any(matches_any(f, [g]) for f in files)}
    assert empty <= {"server/storage/**"}, empty     # storage/ is created at runtime, not tracked
