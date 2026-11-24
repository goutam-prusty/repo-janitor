import sys
import types

import pytest

from app.errors import BudgetExceeded, ConfigError, JanitorError
from app.llm_client import LLMClient, LLMResult, UsageTracker, _RateLimited, _ServerError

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


# ---- Gemini error reporting (SDK fully mocked: no network, no real key) ----------------------
GEMINI_CFG = {**CFG, "provider": "gemini", "model": "gemini-test", "max_retries": 3}
KEY = "k" * 20
# Things that must never reach a user-facing message, even if the SDK stuffs them into its exception text.
LEAKS = ["AIza" + "Q" * 35, "Bearer abc123token", "x-goog-api-key", "SECRET_PROMPT_BODY", "SECRET_RESPONSE_BODY", KEY]


class _SdkError(Exception):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code


@pytest.fixture
def gemini(env, monkeypatch):
    """LLMClient for provider=gemini whose SDK is replaced by a fake that raises/returns queued outcomes."""
    monkeypatch.setenv("TEST_LLM_KEY", KEY)
    monkeypatch.setattr("time.sleep", lambda s: None)
    outcomes, calls = [], []

    class FakeModels:
        def generate_content(self, **kw):
            calls.append(kw)
            out = outcomes.pop(0)
            if isinstance(out, Exception):
                raise out
            return out

    genai = types.ModuleType("google.genai")
    genai.Client = lambda **kw: types.SimpleNamespace(models=FakeModels())
    fake_types = types.ModuleType("google.genai.types")
    fake_types.HttpOptions = lambda **kw: kw
    fake_types.GenerateContentConfig = lambda **kw: kw
    genai.types = fake_types
    google = types.ModuleType("google")
    google.genai = genai
    for name, mod in (("google", google), ("google.genai", genai), ("google.genai.types", fake_types)):
        monkeypatch.setitem(sys.modules, name, mod)
    tracker = UsageTracker(env.state, daily_budget=50, run_budget=50)
    return LLMClient(GEMINI_CFG, tracker), outcomes, calls, tracker


def _ok():
    return types.SimpleNamespace(text="{}", usage_metadata=types.SimpleNamespace(prompt_token_count=1, candidates_token_count=1))


@pytest.mark.parametrize("status", [500, 502, 503, 504])
def test_gemini_server_error_status_is_reported_and_retried(gemini, status):
    c, outcomes, calls, _ = gemini
    outcomes.extend(_SdkError(status, " ".join(LEAKS)) for _ in range(3))
    with pytest.raises(JanitorError) as ei:
        c.complete("s", "p")
    assert str(ei.value) == f"LLM request failed: HTTP {status}"
    assert len(calls) == 3                                     # retry behaviour unchanged: max_retries attempts
    assert not any(leak in str(ei.value) for leak in LEAKS)


def test_gemini_server_error_then_success_is_retried(gemini):
    c, outcomes, calls, tracker = gemini
    outcomes.extend([_SdkError(503, "overloaded"), _SdkError(500, "oops"), _ok()])
    assert c.complete("s", "p").text == "{}"
    assert len(calls) == 3 and tracker.summary()["requests"] == 3


def test_gemini_check_llm_style_single_attempt_reports_status(env, gemini):
    c, outcomes, calls, _ = gemini
    c.cfg = {**c.cfg, "max_retries": 1, "max_tokens": 64}
    outcomes.append(_SdkError(503, " ".join(LEAKS)))
    with pytest.raises(JanitorError) as ei:
        c.complete("s", "p")
    assert str(ei.value) == "LLM request failed: HTTP 503" and len(calls) == 1
    assert calls[0]["config"]["max_output_tokens"] == 64


def test_check_llm_with_server_error_makes_one_attempt_and_reports_status(env, gemini, monkeypatch):
    from app import diagnostics
    _, outcomes, calls, _ = gemini
    env.settings.raw["llm"].update(provider="gemini", model="gemini-test", api_key_env="TEST_LLM_KEY", max_tokens=4000,
                                   temperature=0.2, timeout=5, max_retries=5, max_input_chars=1000, daily_request_budget=10)
    outcomes.extend([_SdkError(502, "bad gateway")] * 3)
    with pytest.raises(JanitorError, match="HTTP 502"):
        diagnostics.check_llm(env.settings)
    assert len(calls) == 1 and calls[0]["config"]["max_output_tokens"] == 64


def test_transport_failure_is_not_reported_as_an_http_status(gemini):
    c, outcomes, calls, _ = gemini
    outcomes.append(ConnectionResetError(" ".join(LEAKS)))     # no .code: a genuine transport error, not a 5xx
    with pytest.raises(JanitorError) as ei:
        c.complete("s", "p")
    msg = str(ei.value)
    assert "ConnectionResetError" in msg and "HTTP" not in msg
    assert not any(leak in msg for leak in LEAKS)


def test_plain_connection_error_that_looks_like_a_status_is_not_an_http_error(client, monkeypatch):
    c, _ = client
    c.tracker.run_budget = c.tracker.daily_budget = 10
    monkeypatch.setattr(c, "_call", lambda s, p: (_ for _ in ()).throw(ConnectionError("503 " + " ".join(LEAKS))))
    with pytest.raises(JanitorError) as ei:
        c.complete("s", "p")
    assert str(ei.value) == "LLM request failed: ConnectionError"
    assert not any(leak in str(ei.value) for leak in LEAKS)


def test_server_error_type_carries_only_the_status():
    e = _ServerError(504)
    assert isinstance(e, ConnectionError) and e.status == 504 and str(e) == "HTTP 504"


def test_unexpected_gemini_status_is_not_retried_and_leaks_nothing(gemini):
    c, outcomes, calls, _ = gemini
    outcomes.append(_SdkError(400, " ".join(LEAKS)))
    with pytest.raises(JanitorError) as ei:
        c.complete("s", "p")
    assert str(ei.value) == "Gemini request failed (400)" and len(calls) == 1
    assert not any(leak in str(ei.value) for leak in LEAKS)


def test_gemini_quota_handling_unchanged(gemini):
    c, outcomes, calls, tracker = gemini
    outcomes.extend(_SdkError(429, "rate limited") for _ in range(3))
    with pytest.raises(BudgetExceeded):                        # 429: retried, then stops without switching models
        c.complete("s", "p")
    assert len(calls) == 3 and tracker.summary()["quota_exhausted"] is True
    with pytest.raises(BudgetExceeded, match="exhausted"):
        c.complete("s", "p")                                   # stays stopped; no further request
    assert len(calls) == 3


def test_gemini_daily_quota_message_stops_immediately(gemini):
    c, outcomes, calls, _ = gemini
    outcomes.append(_SdkError(429, "RESOURCE_EXHAUSTED: quota exceeded, limit per day"))
    with pytest.raises(BudgetExceeded):
        c.complete("s", "p")
    assert len(calls) == 1
