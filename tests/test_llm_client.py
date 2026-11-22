import pytest

from app.errors import BudgetExceeded, ConfigError, JanitorError
from app.llm_client import LLMClient, LLMResult, UsageTracker, _RateLimited

CFG = {"provider": "openai_compatible", "model": "m", "api_key_env": "TEST_LLM_KEY", "base_url": "http://x",
       "temperature": 0.2, "max_tokens": 100, "timeout": 5, "max_retries": 3, "max_input_chars": 1000}


@pytest.fixture
def client(env, monkeypatch):
    monkeypatch.setenv("TEST_LLM_KEY", "k" * 20)
    monkeypatch.setattr("time.sleep", lambda s: None)
    tracker = UsageTracker(env.state, daily_budget=3, run_budget=2)
    return LLMClient(CFG, tracker), tracker


def test_config_errors(env, monkeypatch):
    t = UsageTracker(env.state, 1, 1)
    monkeypatch.delenv("TEST_LLM_KEY", raising=False)
    with pytest.raises(ConfigError, match="not set"):
        LLMClient(CFG, t)
    monkeypatch.setenv("TEST_LLM_KEY", "k" * 20)
    with pytest.raises(ConfigError, match="model"):
        LLMClient({**CFG, "model": ""}, t)
    with pytest.raises(ConfigError, match="provider"):
        LLMClient({**CFG, "provider": "other"}, t)


def test_usage_is_counted_and_per_run_budget_enforced(client, monkeypatch):
    c, tracker = client
    monkeypatch.setattr(c, "_call", lambda s, p: LLMResult("{}", 10, 5))
    c.complete("sys", "p1")
    c.complete("sys", "p2")
    with pytest.raises(BudgetExceeded, match="per-run"):
        c.complete("sys", "p3")
    s = tracker.summary()
    assert s["requests"] == 2 and s["prompt_tokens"] == 20 and s["completion_tokens"] == 10


def test_daily_budget_persists_across_runs(env, client, monkeypatch):
    c, _ = client
    monkeypatch.setattr(c, "_call", lambda s, p: LLMResult("{}", 1, 1))
    c.complete("s", "p"); c.complete("s", "p")
    again = LLMClient(CFG, UsageTracker(env.state, 3, 5))               # new run, same day
    monkeypatch.setattr(again, "_call", lambda s, p: LLMResult("{}", 1, 1))
    again.complete("s", "p")
    with pytest.raises(BudgetExceeded, match="daily"):
        again.complete("s", "p")


def test_rate_limit_retries_then_stops_without_switching_models(client, monkeypatch):
    c, tracker = client
    tracker.run_budget = tracker.daily_budget = 10
    calls = []
    def boom(s, p):
        calls.append(c.cfg["model"])
        raise _RateLimited(1.0)
    monkeypatch.setattr(c, "_call", boom)
    with pytest.raises(BudgetExceeded):
        c.complete("s", "p")
    assert calls == ["m", "m", "m"]
    assert set(calls) == {"m"}                                            # never another model
    with pytest.raises(BudgetExceeded, match="exhausted"):
        c.complete("s", "p")                                              # stays stopped for the day


def test_hard_quota_stops_immediately(client, monkeypatch):
    c, _ = client
    n = []
    def hard(s, p):
        n.append(1)
        raise _RateLimited(None, hard=True)
    monkeypatch.setattr(c, "_call", hard)
    with pytest.raises(BudgetExceeded):
        c.complete("s", "p")
    assert len(n) == 1


def test_transient_error_is_retried(client, monkeypatch):
    c, _ = client
    seq = iter([ConnectionError("503"), LLMResult("ok", 1, 1)])
    def flaky(s, p):
        v = next(seq)
        if isinstance(v, Exception):
            raise v
        return v
    monkeypatch.setattr(c, "_call", flaky)
    assert c.complete("s", "p").text == "ok"


def test_prompt_with_secret_or_too_large_is_refused_before_any_request(client, monkeypatch):
    c, tracker = client
    monkeypatch.setattr(c, "_call", lambda s, p: pytest.fail("request must not be made"))
    with pytest.raises(JanitorError, match="secret"):
        c.complete("s", "key=ghp_" + "a" * 36)
    with pytest.raises(JanitorError, match="limit"):
        c.complete("s", "x" * 5000)
    assert tracker.summary()["requests"] == 0
