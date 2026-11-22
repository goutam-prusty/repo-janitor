import json

import pytest

from app.errors import EmergencyStop
from tests.conftest import FakeLLM, good_proposal, sh


def run(env, llm, mode="dry_run", approve=None):
    return env.runner(llm, approve).run_once(mode=mode)


def test_dry_run_validates_but_changes_nothing(env):
    head = sh("git", "rev-parse", "HEAD", cwd=env.work)
    rec = run(env, FakeLLM(good_proposal()))
    assert rec["outcome"].startswith("dry_run"), rec
    assert rec["tests"][0]["returncode"] == 0
    assert "raise ValueError" in rec["dry_run_diff"]
    assert sh("git", "status", "--porcelain", cwd=env.work) == ""          # tree restored
    assert sh("git", "rev-parse", "HEAD", cwd=env.work) == head              # no commit
    assert "ValueError" not in (env.work / "src" / "calc.py").read_text()
    assert env.history.recent(1)[0]["repository"] == "dummy"


def test_task_comes_from_todo_marker_and_context_is_limited(env):
    llm = FakeLLM(good_proposal())
    run(env, llm)
    _, prompt = llm.calls[0]
    assert "TODO: validate that lo <= hi" in prompt and "=== FILE src/calc.py ===" in prompt
    assert "LICENSE" not in prompt and "ci.yml" not in prompt and "guide.md" not in prompt


def test_skip_when_no_task_and_llm_not_called(env):
    (env.work / "src" / "calc.py").write_text("def f():\n    return 1\n")
    sh("git", "commit", "-am", "remove todo", cwd=env.work)
    llm = FakeLLM()
    rec = run(env, llm)
    assert rec["outcome"] == "skipped: no valid task" and llm.calls == []


def test_llm_can_decline(env):
    rec = run(env, FakeLLM({"decision": "skip", "reason": "no safe change"}))
    assert rec["outcome"].startswith("skipped: LLM") and env.state.load()["daily"]["count"] == 1


def test_assisted_waits_for_approval_and_declining_discards(env):
    seen = {}
    def no(diff, info):
        seen["diff"], seen["info"] = diff, info
        return False
    rec = run(env, FakeLLM(good_proposal()), "assisted", no)
    assert rec["outcome"] == "declined by user" and "ValueError" in seen["diff"]
    assert sh("git", "status", "--porcelain", cwd=env.work) == ""


def test_assisted_approval_commits_and_pushes_after_confirmation(env):
    env.confirm_push()
    rec = run(env, FakeLLM(good_proposal()), "assisted", lambda d, i: True)
    assert rec["outcome"] == "committed and pushed", rec
    assert rec["author"].startswith("Repo Janitor Bot")
    assert sh("git", "branch", "--show-current", cwd=env.work) == "main"      # back on the original branch
    assert rec["branch"].startswith("repo-janitor/") in (True,)
    assert rec["branch"] in sh("git", "branch", "--list", cwd=env.bare)
    assert sh("git", "rev-parse", rec["branch"], cwd=env.bare) == rec["commit"]
    assert sh("git", "rev-parse", "main", cwd=env.bare) == sh("git", "rev-parse", "main", cwd=env.work)
    msg = sh("git", "log", "-1", "--format=%s", rec["branch"], cwd=env.work)
    assert msg == "fix: reject clamp bounds where lo exceeds hi"


def test_first_push_requires_explicit_confirmation(env):
    rec = run(env, FakeLLM(good_proposal()), "autonomous")
    assert rec["outcome"] == "committed locally" and "not been confirmed" in rec["push"]
    assert sh("git", "branch", "--list", cwd=env.bare).strip() == "main" or "repo-janitor" not in sh("git", "branch", "--list", cwd=env.bare)


def test_autonomous_commits_and_pushes_when_enabled(env):
    env.confirm_push()
    rec = run(env, FakeLLM(good_proposal()), "autonomous")
    assert rec["outcome"] == "committed and pushed" and rec["push"] == "pushed"
    assert env.state.load()["tasks"]["dummy"]


def test_autonomous_respects_automatic_commit_flag(env):
    env.settings.raw["git"]["automatic_commit"] = False
    rec = run(env, FakeLLM(good_proposal()), "autonomous")
    assert "automatic_commit is false" in rec["outcome"]
    assert sh("git", "status", "--porcelain", cwd=env.work) == ""


def test_failing_tests_roll_back_the_change(env):
    bad = good_proposal(edits=[{"path": "src/calc.py", "action": "replace", "search": "return sum(values) / len(values)",
                                "replace": "return sum(values) / (len(values) + 1)"}],
                        relevant_files=["src/calc.py"], commit_message="fix: change average calculation")
    rec = run(env, FakeLLM(bad), "autonomous")
    assert rec["outcome"] == "rejected: tests failed" and rec["tests"][0]["returncode"] != 0
    assert sh("git", "status", "--porcelain", cwd=env.work) == ""
    assert "len(values) + 1" not in (env.work / "src" / "calc.py").read_text()


def test_dirty_worktree_blocks_run_without_touching_it(env):
    (env.work / "src" / "calc.py").write_text("human work in progress\n")
    llm = FakeLLM(good_proposal())
    rec = run(env, llm)
    assert rec["outcome"] == "blocked" and llm.calls == []
    assert (env.work / "src" / "calc.py").read_text() == "human work in progress\n"


def test_wrong_branch_blocks_run(env):
    sh("git", "checkout", "-b", "feature", cwd=env.work)
    assert run(env, FakeLLM(good_proposal()))["outcome"] == "blocked"


@pytest.mark.parametrize("path", [".github/ci.yml", "LICENSE", "src/vendor/x.py"])
def test_restricted_edit_rejected_without_emergency_stop(env, path):
    action = "create" if path.startswith("src/vendor") else "replace"
    if action == "create":
        (env.work / "src" / "vendor").mkdir()
        sh("git", "commit", "--allow-empty", "-m", "x", cwd=env.work)
    edit = {"path": path, "action": "create", "content": "x\n"} if action == "create" else \
           {"path": path, "action": "replace", "search": "name: ci" if "github" in path else "MIT", "replace": "name: pwned" if "github" in path else "GPL"}
    rec = run(env, FakeLLM(good_proposal(edits=[edit], relevant_files=[path])))
    assert rec["outcome"] == "rejected", rec
    assert not env.state.stop_requested()


def test_too_many_changed_lines_rejected(env):
    big = good_proposal(edits=[{"path": "src/big.py", "action": "create", "content": "x = 1\n" * 80}],
                        relevant_files=["src/big.py"], commit_message="fix: add a very large module")
    rec = run(env, FakeLLM(big))
    assert rec["outcome"] == "rejected" and any("limit is 50" in p for p in rec["problems"])
    assert not (env.work / "src" / "big.py").exists()


def test_too_many_files_rejected(env):
    edits = [{"path": f"src/m{i}.py", "action": "create", "content": f"v = {i}\n"} for i in range(4)]
    rec = run(env, FakeLLM(good_proposal(edits=edits, relevant_files=[e["path"] for e in edits])))
    assert rec["outcome"] == "rejected" and any("limit is 3" in p for p in rec["problems"])


def test_comment_only_whitespace_and_noop_changes_rejected(env):
    comment = good_proposal(edits=[{"path": "src/calc.py", "action": "replace", "search": "def average(values):",
                                    "replace": "# compute the average\ndef average(values):"}])
    assert run(env, FakeLLM(comment))["outcome"] == "rejected"


def test_secret_in_proposed_patch_rejected(env):
    leak = good_proposal(edits=[{"path": "src/calc.py", "action": "replace", "search": "def average(values):",
                                 "replace": "KEY = 'ghp_" + "a" * 36 + "'\ndef average(values):"}])
    rec = run(env, FakeLLM(leak))
    assert rec["outcome"] == "rejected" and sh("git", "status", "--porcelain", cwd=env.work) == ""


def test_secret_in_source_file_is_never_sent_to_llm(env):
    (env.work / "src" / "calc.py").write_text("# TODO: handle this properly later\nKEY = 'ghp_" + "a" * 36 + "'\n")
    sh("git", "commit", "-am", "oops", cwd=env.work)
    llm = FakeLLM(good_proposal())
    rec = run(env, llm)
    assert llm.calls == [] and rec["outcome"] == "rejected"


def test_invalid_llm_json_rejected_and_task_not_retried_immediately(env):
    assert run(env, FakeLLM("sorry I cannot"))["outcome"] == "rejected"
    rec2 = run(env, FakeLLM(good_proposal()))
    assert rec2["outcome"] == "skipped: no valid task"     # cooldown prevents hammering the same task


def test_stray_files_created_by_tests_cause_rejection(env):
    env.settings.repositories[0].commands["pytest"].argv = [
        __import__("sys").executable, "-c", "open('stray.txt','w').write('x')"]
    rec = run(env, FakeLLM(good_proposal()), "autonomous")
    assert "modified other files" in rec["outcome"]
    assert not (env.work / "stray.txt").exists() and sh("git", "status", "--porcelain", cwd=env.work) == ""


def test_daily_task_limit(env):
    env.settings.raw["execution"]["max_tasks_per_day"] = 1
    run(env, FakeLLM({"decision": "skip", "reason": "x"}))
    assert run(env, FakeLLM())["outcome"] == "skipped: daily task limit reached"


# ---- emergency stop, locks, restart recovery ---------------------------------
def test_emergency_stop_prevents_runs_until_resumed(env):
    env.state.request_stop("test")
    llm = FakeLLM(good_proposal())
    assert run(env, llm)["outcome"] == "stopped" and llm.calls == []
    env.state.clear_stop()
    assert run(env, FakeLLM(good_proposal()))["outcome"].startswith("dry_run")


def test_security_failure_trips_emergency_stop(env):
    sh("git", "remote", "set-url", "origin", "https://github.com/evil/dummy.git", cwd=env.work)
    rec = run(env, FakeLLM(good_proposal()))
    assert rec["outcome"] == "security_stop" and env.state.stop_requested()
    assert run(env, FakeLLM())["outcome"] == "stopped"


def test_overlapping_run_refused_and_stale_lock_recovered(env, monkeypatch):
    import os
    env.state.lock_file.write_text(f"{os.getppid()} now\n")     # live foreign pid
    rec = run(env, FakeLLM(good_proposal()))
    assert rec["outcome"] == "error" and "another run is active" in rec["error"]
    env.state.lock_file.write_text("99999999 crashed-earlier\n")  # dead pid after a crash/restart
    assert run(env, FakeLLM(good_proposal()))["outcome"].startswith("dry_run")
    assert not env.state.lock_file.exists()


def test_state_survives_restart(env):
    run(env, FakeLLM({"decision": "skip", "reason": "x"}))
    from app.state import State
    again = State(env.settings.state_dir)
    assert again.load()["rotation"]["dummy"] == 1 and again.load()["daily"]["count"] == 1


def test_licence_review_flag_blocks_project(env):
    repo = env.settings.repositories[0]
    (env.settings.knowledge_dir / "projects" / "dummy" / "ALLOWED_TASKS.md").write_text(
        "# x\nAUTONOMOUS MODIFICATION DISABLED: custom license requires compliance review.\n")
    llm = FakeLLM(good_proposal())
    rec = run(env, llm)
    assert rec["outcome"] == "blocked" and "licence review" in rec["problems"][0] and llm.calls == []
    repo.compliance_review_done = True
    assert run(env, FakeLLM(good_proposal()))["outcome"].startswith("dry_run")


def test_logs_never_contain_secrets(env, monkeypatch):
    monkeypatch.setenv("GITHUB_TOKEN", "ghp_" + "z" * 36)
    leak = good_proposal(rationale="token is ghp_" + "z" * 36)
    run(env, FakeLLM(leak))
    text = (env.settings.log_dir / "runs.jsonl").read_text()
    assert "ghp_" + "z" * 36 not in text
