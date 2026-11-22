import json
import sys

import pytest

from app import diagnostics
from app.command_runner import expand_argv
from app.config import CommandSpec
from app.errors import SecurityError
from app.llm_client import LLMResult
from tests.conftest import FakeLLM, good_proposal, sh


# ---- baseline gate -----------------------------------------------------------------------
def test_failing_baseline_blocks_before_any_llm_request(env):
    env.settings.repositories[0].commands["pytest"].argv = [sys.executable, "-c", "raise SystemExit(1)"]
    llm = FakeLLM(good_proposal())
    rec = env.runner(llm).run_once(mode="dry_run")
    assert rec["outcome"] == "blocked" and "baseline" in rec["problems"][0]
    assert llm.calls == [] and env.state.load().get("usage") is None      # no API quota spent
    assert rec["baseline"][0]["returncode"] == 1


def test_baseline_leftovers_are_cleaned_and_tree_stays_clean(env):
    env.settings.repositories[0].commands["pytest"].argv = [
        sys.executable, "-c", "open('leftover.txt','w').write('x')"]
    rec = env.runner(FakeLLM(good_proposal())).run_once(mode="dry_run")
    assert "leftover.txt" not in sh("git", "status", "--porcelain", cwd=env.work)
    assert rec["baseline"][0]["returncode"] == 0


def test_baseline_defaults_to_non_placeholder_test_commands(env):
    from app.config import load_settings
    import yaml
    repos = yaml.safe_load((env.cfgdir / "repositories.yaml").read_text())
    r = repos["repositories"][0]
    r["commands"]["related"] = {"argv": ["echo", "{changed_files}"]}
    r["test_commands"] = ["pytest", "related"]
    (env.cfgdir / "repositories.yaml").write_text(yaml.safe_dump(repos))
    s = load_settings(env.cfgdir / "settings.yaml")
    assert s.repositories[0].baseline_commands == ["pytest"]
    r["baseline_commands"] = ["related"]
    (env.cfgdir / "repositories.yaml").write_text(yaml.safe_dump(repos))
    with pytest.raises(Exception, match="changed_files"):
        load_settings(env.cfgdir / "settings.yaml")


# ---- {changed_files} ---------------------------------------------------------------------
def test_changed_files_placeholder_expands_to_checked_paths():
    assert expand_argv(["jest", "--findRelatedTests", "{changed_files}"], ["a/b.js", "c.js"]) == \
        ["jest", "--findRelatedTests", "a/b.js", "c.js"]


@pytest.mark.parametrize("files", [None, [], ["-rf"], ["--config=evil.js"]])
def test_changed_files_rejects_empty_or_option_like_names(files):
    with pytest.raises(SecurityError):
        expand_argv(["jest", "{changed_files}"], files)


def test_changed_files_must_be_standalone_argument():
    with pytest.raises(SecurityError):
        expand_argv(["jest", "x{changed_files}"], ["a.js"])


def test_task_specific_tests_receive_changed_files(env, tmp_path):
    import yaml
    from app.config import load_settings
    out = tmp_path / "args.txt"
    repos = yaml.safe_load((env.cfgdir / "repositories.yaml").read_text())
    r = repos["repositories"][0]
    script = tmp_path / "record_args.py"
    script.write_text(f"import sys\nopen(r'{out}', 'w').write(' '.join(sys.argv[1:]))\n")
    r["commands"]["rel"] = {"argv": [sys.executable, str(script), "{changed_files}"]}
    r["tasks"] = [{"id": "t1", "title": "Validate clamp bounds", "description": "d", "files": ["src/calc.py"], "test_commands": ["rel"]}]
    (env.cfgdir / "repositories.yaml").write_text(yaml.safe_dump(repos))
    s = load_settings(env.cfgdir / "settings.yaml")
    from app.runner import Runner
    rec = Runner(s, env.state, env.history, llm=FakeLLM(good_proposal()), echo=lambda *_: None).run_once(mode="dry_run")
    assert rec["outcome"].startswith("dry_run"), rec
    assert out.read_text() == "src/calc.py" and rec["tests"][0]["id"] == "rel"


# ---- LLM request audit ------------------------------------------------------------------
def test_every_llm_request_is_audited_without_content_by_default(env):
    env.runner(FakeLLM(good_proposal())).run_once(mode="dry_run")
    rows = [json.loads(x) for x in (env.settings.log_dir / "llm_audit.jsonl").read_text().splitlines()]
    assert rows[0]["files_sent"] == ["src/calc.py"] and rows[0]["secret_scan"] == "clean"
    assert len(rows[0]["sha256"]) == 64 and "saved_to" not in rows[0]
    assert not (env.settings.log_dir / "prompts").exists()


def test_save_prompts_writes_the_exact_prompt_for_inspection(env):
    env.settings.raw["llm"]["save_prompts"] = True
    llm = FakeLLM(good_proposal())
    env.runner(llm).run_once(mode="dry_run")
    saved = next((env.settings.log_dir / "prompts").iterdir()).read_text()
    assert llm.calls[0][1] in saved and "### SYSTEM" in saved


# ---- exposure audit ---------------------------------------------------------------------
def test_exposure_audit_clean_after_normal_run(env, monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "AIza" + "x" * 35)
    monkeypatch.setenv("GITHUB_TOKEN", "ghp_" + "y" * 36)
    env.runner(FakeLLM(good_proposal())).run_once(mode="dry_run")
    findings, info = diagnostics.audit_exposure(env.settings)
    assert findings == [] and info["llm_requests_audited"] == 1 and "GITHUB_TOKEN" in info["secret_values_checked"]


def test_exposure_audit_detects_planted_secret_and_bad_audit_rows(env, monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "supersecretkeyvalue123")
    env.settings.log_dir.mkdir(parents=True, exist_ok=True)
    (env.settings.log_dir / "repo_janitor.log").write_text("oops supersecretkeyvalue123 leaked\n")
    (env.settings.log_dir / "llm_audit.jsonl").write_text(json.dumps(
        {"repository": "dummy", "files_sent": [".env", "src/vendor/x.py", "other/x.py"], "secret_scan": "FINDINGS", "sha256": "a" * 64}) + "\n")
    msgs = " | ".join(f.problem for f in diagnostics.audit_exposure(env.settings)[0])
    for expect in ("value of $GEMINI_API_KEY", "sensitive file sent", "restricted file sent", "outside allowed_paths", "secret findings"):
        assert expect in msgs


# ---- minimal LLM ping -------------------------------------------------------------------
def test_check_llm_makes_exactly_one_small_request(env, monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "k" * 20)
    env.settings.raw["llm"].update(provider="openai_compatible", model="m", api_key_env="GEMINI_API_KEY", max_tokens=4000)
    seen = []
    def fake_call(self, system, prompt):
        seen.append((self.cfg["max_tokens"], self.cfg["max_retries"], prompt))
        return LLMResult('{"status": "ok"}', 12, 6)
    monkeypatch.setattr("app.llm_client.LLMClient._call", fake_call)
    out = diagnostics.check_llm(env.settings)
    assert seen == [(64, 1, 'Return exactly {"status": "ok"}')] and out["usage_today"]["requests"] == 1
    assert "dummy" not in seen[0][2] and out["reply"] == '{"status": "ok"}'


def test_check_llm_respects_daily_budget_and_never_retries(env, monkeypatch):
    from app.errors import BudgetExceeded
    from app.llm_client import _RateLimited
    monkeypatch.setenv("GEMINI_API_KEY", "k" * 20)
    env.settings.raw["llm"].update(provider="openai_compatible", model="m", api_key_env="GEMINI_API_KEY")
    calls = []
    monkeypatch.setattr("app.llm_client.LLMClient._call", lambda self, s, p: (calls.append(1), (_ for _ in ()).throw(_RateLimited(1.0)))[1])
    with pytest.raises(BudgetExceeded):
        diagnostics.check_llm(env.settings)
    assert len(calls) == 1


# ---- command / path verification --------------------------------------------------------
def test_verify_commands_reports_ok_fail_and_warn(env):
    repo = env.settings.repositories[0]
    repo.allowed_paths.append("nothing/here/**")
    repo.commands["badexe"] = CommandSpec("badexe", ["definitely-missing-binary-xyz"])
    repo.commands["yarnlint"] = CommandSpec("yarnlint", [sys.executable, "-c", "pass"])
    (env.work / "package.json").write_text(json.dumps({"scripts": {"lint:check": "eslint ."}}))
    repo.commands["lint"] = CommandSpec("lint", ["npm", "run", "lint:check"])
    repo.commands["nolint"] = CommandSpec("nolint", ["npm", "run", "nonexistent"])
    rows = {(s, subj.split(":")[0]): d for s, subj, d in diagnostics.verify_commands(repo, env.settings)}
    assert rows[("FAIL", "command badexe")].startswith("executable")
    assert ("WARN", "allowed_paths nothing/here/**") in rows
    assert ("OK", "allowed_paths src/**") in rows
    import shutil
    if shutil.which("npm"):
        assert ("OK", "command lint") in rows and rows[("FAIL", "command nolint")].startswith("no script")
