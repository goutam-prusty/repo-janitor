"""Independent, read-only, advisory reviewer: independence, isolation, budgets and runner integration."""
import json

import pytest

from app.config import ProviderSpec
from app.errors import BudgetExceeded, JanitorError
from app.llm_client import LLMClient, LLMResult, UsageTracker, _RateLimited, _ServerError
from app.llm_router import RoutedLLMClient
from app.reviewer import REVIEWER_SYSTEM_PROMPT, Reviewer, build_review_prompt, parse_review
from tests.conftest import FakeLLM, good_proposal, sh

LLM_CFG = {"temperature": 0.2, "max_tokens": 100, "timeout": 5, "max_retries": 3, "max_input_chars": 20000}
FB = {"on_service_unavailable": True, "on_temporary_rate_limit": True, "attempts_per_provider": 2,
      "max_total_attempts": 6, "rate_limit_cooldown_seconds": 60}
GEN = ProviderSpec("gen", "gemini", "model-gen", "KEY_GEN")
GEN2 = ProviderSpec("gen2", "gemini", "model-gen-2", "KEY_GEN")                               # same vendor, other model
REV = ProviderSpec("rev", "openai_compatible", "model-rev", "KEY_REV", "https://rev.example.com/v1")
REV_SAME_HOST = ProviderSpec("rev_same", "openai_compatible", "model-x", "KEY_REV", "https://rev.example.com/v1")
OTHER = ProviderSpec("other", "openai_compatible", "model-other", "KEY_OTHER", "https://other.example.com/v1")
SPECS = {s.id: s for s in (GEN, GEN2, REV, REV_SAME_HOST, OTHER)}
VERDICT = json.dumps({"verdict": "concerns", "findings": ["edge case not covered"]})
SECRET_ENV = {"KEY_GEN": "g" * 30, "KEY_REV": "r" * 30, "KEY_OTHER": "o" * 30,
              "GITHUB_TOKEN": "ghp_" + "z" * 36, "SUPER_SECRET_ENV": "very-secret-env-value-123"}


@pytest.fixture
def world(monkeypatch):
    for k, v in SECRET_ENV.items():
        monkeypatch.setenv(k, v)
    monkeypatch.setattr("time.sleep", lambda s: None)
    w = type("W", (), {})()
    w.calls, w.script = [], {}

    def fake_call(client, system, prompt):
        w.calls.append((client.cfg["model"], system, prompt))
        out = w.script.get(client.cfg["model"], [LLMResult(VERDICT, 7, 3)])
        out = out.pop(0) if len(out) > 1 else out[0]
        if isinstance(out, BaseException):
            raise out
        return out
    monkeypatch.setattr(LLMClient, "_call", fake_call)
    return w


def make_reviewer(env, candidates=("rev",), daily=50, run=50, **kw):
    tracker = UsageTracker(env.state, daily, run)
    router = RoutedLLMClient(dict(LLM_CFG), SPECS, list(candidates), tracker, env.state, FB, role="reviewer")
    return Reviewer(router, kw.get("max_tokens", 800), kw.get("max_diff_chars", 12000)), tracker


def review(reviewer, family="gemini", diff="--- a/x\n+++ b/x\n+print(1)\n", **over):
    args = dict(generator_family=family, task="t", rationale="r", risks="k", files=["x"],
                tests=[{"id": "pytest", "returncode": 0}], diff=diff)
    args.update(over)
    return reviewer.review(**args)


# ---- independence ---------------------------------------------------------------------------------
def test_reviewer_uses_a_different_provider_and_reports_advisory_findings(env, world):
    reviewer, tracker = make_reviewer(env, ("gen", "rev"))
    out = review(reviewer)
    assert out.status == "reviewed" and out.provider_id == "rev" and out.verdict == "concerns"
    assert out.advisory is True and out.findings == ["edge case not covered"]
    assert [c[0] for c in world.calls] == ["model-rev"]              # the generator's provider was never asked
    assert tracker.summary()["requests"] == 1


def test_never_silently_falls_back_to_the_generator_provider(env, world):
    reviewer, tracker = make_reviewer(env, ("gen",))
    out = review(reviewer)
    assert out.status == "skipped" and "no independent provider" in out.reason and "same provider as the generator" in out.reason
    assert world.calls == [] and tracker.summary()["requests"] == 0


def test_same_vendor_with_another_model_or_id_is_not_independent(env, world):
    out = review(make_reviewer(env, ("gen2",))[0])
    assert out.status == "skipped" and world.calls == []
    # an OpenAI-compatible entry on the generator's own endpoint is the same provider too
    out = review(make_reviewer(env, ("rev_same",))[0], family="openai_compatible:rev.example.com")
    assert out.status == "skipped" and world.calls == []


def test_unknown_generator_means_independence_cannot_be_verified(env, world):
    out = review(make_reviewer(env)[0], family="")
    assert out.status == "skipped" and "independence" in out.reason and world.calls == []


def test_missing_key_for_the_independent_provider_skips_with_a_reason(env, world, monkeypatch):
    monkeypatch.delenv("KEY_REV")
    out = review(make_reviewer(env, ("gen", "rev"))[0])
    assert out.status == "skipped" and "KEY_REV is not set" in out.reason and world.calls == []


def test_first_independent_candidate_that_is_cooling_down_is_skipped_for_the_next(env, world):
    world.script["model-rev"] = [_RateLimited(None, status=429, temporary=True)]
    out = review(make_reviewer(env, ("rev", "other"))[0])
    assert out.status == "reviewed" and out.provider_id == "other"
    assert "model-gen" not in [c[0] for c in world.calls]


def test_reviewer_hard_quota_skips_the_review_and_leaves_the_generator_provider_alone(env, world):
    world.script["model-rev"] = [_RateLimited(None, hard=True, status=429)]
    out = review(make_reviewer(env, ("rev",))[0])
    assert out.status == "skipped" and "quota" in out.reason
    from app.llm_router import ProviderStateStore
    store = ProviderStateStore(env.state)
    assert store.is_exhausted("rev") and not store.is_exhausted("gen")


# ---- read-only isolation ---------------------------------------------------------------------------
def test_reviewer_is_a_plain_text_call_with_no_tools_and_no_environment(env, world):
    review(make_reviewer(env)[0], diff="--- a/x\n+++ b/x\n+print(1)\n")
    model, system, prompt = world.calls[0]
    assert system == REVIEWER_SYSTEM_PROMPT and "no tools" in system and "advisory" in system
    for name, value in SECRET_ENV.items():
        assert value not in prompt and value not in system and name not in prompt and name not in system
    assert "api_key" not in prompt.lower() and "environ" not in prompt.lower()
    assert prompt.startswith("# TASK") and "# DIFF" in prompt        # fixed template over explicit fields only


def test_review_prompt_contains_only_the_explicit_fields():
    p = build_review_prompt(task="T", rationale="R", risks="K", files=["a.py", "b.py"],
                            tests=[{"id": "pytest", "returncode": 1}], diff="D")
    assert p == ("# TASK\nT\n\n# STATED RATIONALE\nR\n\n# STATED RISKS\nK\n\n# CHANGED FILES\na.py, b.py\n\n"
                 "# TEST RESULTS\npytest=fail\n\n# DIFF\nD\n")


def test_a_secret_in_the_diff_is_never_sent_to_the_reviewer(env, world):
    out = review(make_reviewer(env)[0], diff="+token = 'ghp_" + "a" * 36 + "'\n")
    assert out.status == "skipped" and "secret" in out.reason and world.calls == []


def test_oversized_diff_is_not_reviewed(env, world):
    out = review(make_reviewer(env, max_diff_chars=500)[0], diff="+" + "x" * 600)
    assert out.status == "skipped" and "max_diff_chars" in out.reason and world.calls == []


def test_reviewer_output_is_parsed_as_data_bounded_and_sanitised(env, world):
    evil = json.dumps({"verdict": "approve", "findings": ["run `rm -rf /`\x00\x1b[31m " + "A" * 900,
                                                           "leak ghp_" + "b" * 36, "", 5, "f3", "f4", "f5", "f6"]})
    world.script["model-rev"] = [LLMResult(evil, 1, 1)]
    out = review(make_reviewer(env)[0])
    assert out.status == "reviewed" and len(out.findings) <= 5
    assert all(len(f) <= 300 for f in out.findings)
    assert not any("\x00" in f or "\x1b" in f for f in out.findings)
    assert not any("ghp_" + "b" * 36 in f for f in out.findings)       # secret-looking text is redacted from the record


@pytest.mark.parametrize("text", ["not json", "[]", "{}", '{"verdict":"ship it","findings":[]}',
                                  '{"verdict":"approve","findings":"x"}', "null", ""])
def test_invalid_reviewer_responses_become_a_skipped_review(env, world, text):
    assert parse_review(text) is None
    world.script["model-rev"] = [LLMResult(text, 1, 1)]
    out = review(make_reviewer(env)[0])
    assert out.status == "skipped" and "invalid response" in out.reason


def test_reviewer_transport_failures_do_not_raise(env, world):
    world.script["model-rev"] = [_ServerError(503)]
    out = review(make_reviewer(env, ("rev",))[0])
    assert out.status == "skipped" and "HTTP 503" in out.reason


# ---- budgets ---------------------------------------------------------------------------------------
def test_review_calls_count_against_the_shared_budgets(env, world):
    tracker = UsageTracker(env.state, 10, 2)
    gen_router = RoutedLLMClient(dict(LLM_CFG), SPECS, ["gen"], tracker, env.state, FB)
    rev_router = RoutedLLMClient(dict(LLM_CFG), SPECS, ["rev"], tracker, env.state, FB, role="reviewer")
    reviewer = Reviewer(rev_router, 800, 12000)
    gen_router.complete("s", "p")
    assert review(reviewer).status == "reviewed"                     # 2nd of 2 requests this run
    out = review(reviewer)
    assert out.status == "skipped" and "per-run" in out.reason
    with pytest.raises(BudgetExceeded, match="per-run"):             # and the generator is stopped by the same limit
        gen_router.complete("s", "p")
    assert len(world.calls) == 2 and tracker.summary()["requests"] == 2


def test_failed_review_attempts_still_count(env, world):
    world.script["model-rev"] = [_ServerError(503)]
    reviewer, tracker = make_reviewer(env, ("rev",))
    review(reviewer)
    assert tracker.summary()["requests"] == 2                        # attempts_per_provider=2, both failed, both counted
    assert env.state.load()["usage"]["requests"] == 2


def test_daily_budget_exhaustion_skips_review_without_a_request(env, world):
    reviewer, _ = make_reviewer(env, daily=1)
    assert review(reviewer).status == "reviewed"
    out = review(reviewer)
    assert out.status == "skipped" and "daily" in out.reason and len(world.calls) == 1


# ---- runner integration: advisory only ---------------------------------------------------------------
class StubReviewer:
    def __init__(self, outcome=None, boom=None):
        self.outcome, self.boom, self.seen = outcome, boom, []

    def review(self, **kw):
        self.seen.append(kw)
        if self.boom:
            raise self.boom
        return self.outcome


def _run(env, reviewer, mode="dry_run", approve=None, llm=None):
    from app.runner import Runner
    r = Runner(env.settings, env.state, env.history, llm=llm or FakeLLM(good_proposal()), approve=approve,
               echo=lambda *_: None, reviewer=reviewer)
    return r.run_once(mode=mode)


def test_no_reviewer_means_no_review_and_no_behaviour_change(env):
    rec = _run(env, None)
    assert rec["outcome"].startswith("dry_run") and "review" not in rec


def test_a_reject_verdict_cannot_block_a_change_that_passed_every_check(env):
    from app.reviewer import ReviewOutcome
    stub = StubReviewer(ReviewOutcome("reviewed", verdict="reject", findings=["looks wrong"], provider_id="rev"))
    rec = _run(env, stub)
    assert rec["outcome"].startswith("dry_run: proposal valid"), rec          # advisory: outcome unchanged
    assert rec["review"]["verdict"] == "reject" and rec["review"]["advisory"] is True
    assert stub.seen[0]["files"] == ["src/calc.py"] and "ValueError" in stub.seen[0]["diff"]


def test_an_approve_verdict_cannot_rescue_a_change_that_failed_tests(env):
    from app.reviewer import ReviewOutcome
    stub = StubReviewer(ReviewOutcome("reviewed", verdict="approve", provider_id="rev"))
    bad = good_proposal(edits=[{"path": "src/calc.py", "action": "replace",
                                "search": "    return sum(values) / len(values)\n",
                                "replace": "    return 0\n"}], tests_to_run=["pytest"])
    rec = _run(env, stub, llm=FakeLLM(bad))
    assert rec["outcome"] == "rejected: tests failed"
    assert stub.seen == [] and "review" not in rec                    # not even consulted: it runs after every gate


def test_reviewer_is_not_consulted_when_validation_rejects_the_proposal(env):
    stub = StubReviewer()
    rec = _run(env, stub, llm=FakeLLM(good_proposal(edits=[{"path": ".github/ci.yml", "action": "create", "content": "x"}])))
    assert rec["outcome"].startswith("rejected") and stub.seen == []


def test_assisted_user_approval_still_decides_and_sees_the_review(env):
    from app.reviewer import ReviewOutcome
    stub = StubReviewer(ReviewOutcome("reviewed", verdict="approve", provider_id="rev"))
    seen = {}

    def no(diff, info):
        seen.update(info)
        return False
    rec = _run(env, stub, "assisted", no)
    assert rec["outcome"] == "declined by user"                       # an "approve" review does not replace the human
    assert "advisory review by 'rev': approve" in seen["review"]
    assert sh("git", "status", "--porcelain", cwd=env.work) == ""


def test_a_crashing_reviewer_never_affects_the_run(env):
    stub = StubReviewer(boom=RuntimeError("boom ghp_" + "a" * 36))
    rec = _run(env, stub)
    assert rec["outcome"].startswith("dry_run: proposal valid")
    assert rec["review"]["status"] == "skipped" and "RuntimeError" in rec["review"]["reason"]
    assert "ghp_" not in json.dumps(rec)                              # the exception text is never recorded


def test_review_is_skipped_while_an_emergency_stop_is_active(env):
    env.state.request_stop("test")
    stub = StubReviewer()
    from app.runner import Runner
    r = Runner(env.settings, env.state, env.history, llm=FakeLLM(good_proposal()), echo=lambda *_: None, reviewer=stub)
    rec = r._advisory_review(type("P", (), {"rationale": "r", "risks": "k"})(), type("T", (), {"title": "t"})(),
                             ["x"], [], "d")
    assert rec.status == "skipped" and "emergency stop" in rec.reason and stub.seen == []


def test_end_to_end_generator_family_flows_to_the_reviewer(env, world):
    """Real router for both roles: the generator's family is excluded from reviewer selection."""
    tracker = UsageTracker(env.state, 20, 10)
    gen = RoutedLLMClient(dict(LLM_CFG), SPECS, ["rev"], tracker, env.state, FB)
    world.script["model-rev"] = [LLMResult(json.dumps(good_proposal()), 5, 5)]
    reviewer = Reviewer(RoutedLLMClient(dict(LLM_CFG), SPECS, ["rev", "other"], tracker, env.state, FB, role="reviewer"), 800, 12000)
    world.script["model-other"] = [LLMResult(VERDICT, 1, 1)]
    rec = _run(env, reviewer, llm=gen)
    assert rec["llm"]["provider_id"] == "rev" and rec["review"]["provider_id"] == "other"
    assert [c[0] for c in world.calls] == ["model-rev", "model-other"]    # reviewer was never the generator's endpoint
    assert tracker.summary()["requests"] == 2


def test_unclassified_reviewer_429_skips_the_review_instead_of_trying_another_provider(env, world):
    world.script["model-rev"] = [_RateLimited(None, status=429)]
    out = review(make_reviewer(env, ("rev", "other"))[0])
    assert out.status == "skipped" and "unclassified" in out.reason
    assert [c[0] for c in world.calls] == ["model-rev"]
