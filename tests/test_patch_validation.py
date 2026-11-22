import json

import pytest

from app.errors import ProposalError, SecurityError
from app.patch_manager import apply_plan, meaningfulness_problems, parse_edits, plan_edits, rollback
from app.validator import parse_proposal, validate_diff, validate_proposal
from tests.conftest import good_proposal

ALLOWED = ["src/**", "tests/**", "docs/**"]


def test_parse_proposal_accepts_fenced_json_and_skip():
    p = parse_proposal("```json\n" + json.dumps(good_proposal()) + "\n```")
    assert p.decision == "propose" and p.edits[0].path == "src/calc.py"
    assert parse_proposal('{"decision":"skip","reason":"nothing safe"}').decision == "skip"


@pytest.mark.parametrize("text", ["not json", "[1,2]", '{"decision":"explode"}', '{"decision":"propose"}'])
def test_invalid_llm_output_rejected(text):
    with pytest.raises(ProposalError):
        parse_proposal(text)


def test_edit_requires_unique_search_text(env):
    (env.work / "src" / "dup.py").write_text("x = 1\nx = 1\n")
    edits = parse_edits([{"path": "src/dup.py", "search": "x = 1", "replace": "x = 2"}])
    with pytest.raises(ProposalError, match="exactly once"):
        plan_edits(env.work, edits, ALLOWED, [])


def test_edit_search_not_found_and_noop(env):
    with pytest.raises(ProposalError, match="exactly once"):
        plan_edits(env.work, parse_edits([{"path": "src/calc.py", "search": "nonexistent", "replace": "y"}]), ALLOWED, [])
    with pytest.raises(ProposalError, match="no-op"):
        plan_edits(env.work, parse_edits([{"path": "src/calc.py", "search": "def average", "replace": "def average"}]), ALLOWED, [])


def test_plan_rejects_restricted_and_traversal(env):
    for path in (".github/ci.yml", "LICENSE", "../outside.txt", "src/../.github/x"):
        with pytest.raises((SecurityError, ProposalError)):
            plan_edits(env.work, parse_edits([{"path": path, "action": "create", "content": "x"}]), ALLOWED, [])


def test_create_refuses_existing_file(env):
    with pytest.raises(ProposalError, match="already exists"):
        plan_edits(env.work, parse_edits([{"path": "src/calc.py", "action": "create", "content": "x"}]), ALLOWED, [])


def test_rollback_restores_files_and_removes_new_ones(env):
    before = (env.work / "src" / "calc.py").read_bytes()
    plan = plan_edits(env.work, parse_edits([
        {"path": "src/calc.py", "search": "def average", "replace": "def mean"},
        {"path": "src/new.py", "action": "create", "content": "x = 1\n"}]), ALLOWED, [])
    applied = apply_plan(env.work, plan)
    assert (env.work / "src" / "new.py").exists()
    rollback(env.work, applied)
    assert (env.work / "src" / "calc.py").read_bytes() == before and not (env.work / "src" / "new.py").exists()


def test_crlf_files_are_preserved(env):
    f = env.work / "src" / "crlf.py"
    f.write_bytes(b"a = 1\r\nb = 2\r\n")
    plan = plan_edits(env.work, parse_edits([{"path": "src/crlf.py", "search": "a = 1\nb = 2\n", "replace": "a = 1\nb = 3\n"}]), ALLOWED, [])
    assert plan["src/crlf.py"][1] == b"a = 1\r\nb = 3\r\n"


def test_meaningfulness_rejects_whitespace_comment_and_version_changes():
    ws = "--- a/x.py\n+++ b/x.py\n-x = 1\n+x  =  1\n"
    assert any("whitespace" in p for p in meaningfulness_problems(ws, ["x.py"]))
    cm = "--- a/x.py\n+++ b/x.py\n+# this is a helpful comment\n"
    assert any("comment" in p for p in meaningfulness_problems(cm, ["x.py"]))
    js = "--- a/x.ts\n+++ b/x.ts\n+// note\n"
    assert any("comment" in p for p in meaningfulness_problems(js, ["x.ts"]))
    ver = "--- a/pyproject.toml\n+++ b/pyproject.toml\n-version = \"1.0.0\"\n+version = \"1.0.1\"\n"
    assert any("version" in p for p in meaningfulness_problems(ver, ["pyproject.toml"]))
    assert meaningfulness_problems("", []) == ["diff is empty (no-op change)"]
    real = "--- a/x.py\n+++ b/x.py\n-return a\n+return a or 0\n"
    assert meaningfulness_problems(real, ["x.py"]) == []
    docs = "--- a/d.md\n+++ b/d.md\n+Clarified the provider setup.\n"
    assert meaningfulness_problems(docs, ["d.md"]) == []


def test_change_size_limits():
    assert validate_diff("+a\n-b\n", ["x.py"], 40, 20, 50)[0].startswith("changes 60 lines")
    assert not [p for p in validate_diff("-return a\n+return a or 0\n", ["x.py"], 1, 1, 50) if "limit" in p]


def test_secret_in_diff_rejected():
    diff = "+++ b/x.py\n+KEY = 'ghp_" + "a" * 36 + "'\n"
    assert any("secret" in p for p in validate_diff(diff, ["x.py"], 1, 0, 50))


def test_proposal_validation_rules(env):
    repo = env.settings.repositories[0]
    ok = parse_proposal(json.dumps(good_proposal()))
    assert validate_proposal(ok, repo, 3) == []
    bad_msg = parse_proposal(json.dumps(good_proposal(commit_message="Updated stuff")))
    assert any("Conventional" in p for p in validate_proposal(bad_msg, repo, 3))
    bad_cmd = parse_proposal(json.dumps(good_proposal(tests_to_run=["rm -rf /"])))
    assert any("non-allowlisted" in p for p in validate_proposal(bad_cmd, repo, 3))
    unlisted = parse_proposal(json.dumps(good_proposal(relevant_files=["src/other.py"])))
    assert any("not listed" in p for p in validate_proposal(unlisted, repo, 3))
    many = good_proposal(relevant_files=[f"src/f{i}.py" for i in range(4)],
                         edits=[{"path": f"src/f{i}.py", "action": "create", "content": "x=1\n"} for i in range(4)])
    assert any("limit is 3" in p for p in validate_proposal(parse_proposal(json.dumps(many)), repo, 3))
    leaky = parse_proposal(json.dumps(good_proposal(rationale="uses key ghp_" + "b" * 36)))
    assert any("secret" in p for p in validate_proposal(leaky, repo, 3))
