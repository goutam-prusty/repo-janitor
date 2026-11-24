"""Multi-provider routing: fallback policy, no-fallback cases, global budgets and attempt counting.

No network and no real keys: `LLMClient._call` is replaced by a per-model script of outcomes, except in the
"real error path" tests, which feed genuine HTTP / SDK errors through the unmodified provider code.
"""
import io
import json
import sys
import types
import urllib.error

import pytest

from app.config import ProviderSpec
from app.errors import BudgetExceeded, ConfigError, JanitorError, ProviderUnavailable
from app.llm_client import LLMClient, LLMResult, UsageTracker, _RateLimited, _ServerError
from app.llm_router import ProviderStateStore, RoutedLLMClient

LLM_CFG = {"temperature": 0.2, "max_tokens": 100, "timeout": 5, "max_retries": 3, "max_input_chars": 1000}
FB = {"on_service_unavailable": True, "on_temporary_rate_limit": True, "attempts_per_provider": 2,
      "max_total_attempts": 6, "rate_limit_cooldown_seconds": 60}
KEY_A, KEY_B = "a" * 24, "b" * 24
LEAKS = ["AIza" + "Q" * 35, "Bearer abc123token", "x-goog-api-key", "SECRET_PROMPT_BODY", "SECRET_RESPONSE_BODY",
         KEY_A, KEY_B, "https://secret-endpoint.example.net/v1"]

A = ProviderSpec("prov_a", "openai_compatible", "model-a", "KEY_A", "https://a.example.com/v1")
B = ProviderSpec("prov_b", "openai_compatible", "model-b", "KEY_B", "https://b.example.com/v1")
C = ProviderSpec("prov_c", "gemini", "model-c", "KEY_C")
D = ProviderSpec("prov_d", "gemini", "model-d", "KEY_C")          # second official-SDK entry, used as an SDK fallback target
SPECS = {s.id: s for s in (A, B, C, D)}


def ok(text="{}"):
    return LLMResult(text, 10, 5)


class World:
    """Scripted outcomes per model id; records every network attempt."""

    def __init__(self, monkeypatch):
        self.script: dict[str, list] = {}
        self.calls: list[tuple[str, str, str]] = []                 # (model, system, prompt)
        self.sleeps: list[float] = []
        world = self
        monkeypatch.setattr(LLMClient, "_call", lambda client, system, prompt: world._call(client, system, prompt))
        monkeypatch.setattr("time.sleep", self.sleeps.append)

    def _call(self, client, system, prompt):
        model = client.cfg["model"]
        self.calls.append((model, system, prompt))
        queue = self.script.get(model, [ok()])
        out = queue.pop(0) if len(queue) > 1 else queue[0]
        if isinstance(out, BaseException):
            raise out
        return out

    def models(self):
        return [c[0] for c in self.calls]


@pytest.fixture
def world(monkeypatch):
    monkeypatch.setenv("KEY_A", KEY_A)
    monkeypatch.setenv("KEY_B", KEY_B)
    monkeypatch.setenv("KEY_C", "c" * 24)
    return World(monkeypatch)


def make(env, order=("prov_a", "prov_b"), daily=50, run=50, fb=None, role="generator"):
    tracker = UsageTracker(env.state, daily_budget=daily, run_budget=run)
    router = RoutedLLMClient(dict(LLM_CFG), SPECS, list(order), tracker, env.state, {**FB, **(fb or {})}, role=role)
    return router, tracker


# ---- multiple providers ------------------------------------------------------------------------
def test_primary_provider_is_used_first_and_each_provider_uses_its_own_key_and_endpoint(env, monkeypatch):
    monkeypatch.setenv("KEY_A", KEY_A)
    monkeypatch.setenv("KEY_B", KEY_B)
    seen = []

    def fake_urlopen(req, timeout):
        seen.append((req.full_url, req.get_header("Authorization")))
        return io.BytesIO(json.dumps({"choices": [{"message": {"content": "{}"}}], "usage": {}}).encode())

    class Ctx(io.BytesIO):
        def __enter__(self): return self
        def __exit__(self, *a): return False
    monkeypatch.setattr("urllib.request.urlopen", lambda req, timeout: Ctx(fake_urlopen(req, timeout).read()))
    router, _ = make(env, order=("prov_b", "prov_a"))
    res = router.complete("sys", "p")
    assert res.provider_id == "prov_b" and res.model == "model-b" and res.fallbacks == ()
    assert seen == [("https://b.example.com/v1/chat/completions", f"Bearer {KEY_B}")]    # B's key, B's endpoint only


def test_providers_are_independent_states_not_a_shared_switch(env, world):
    router, tracker = make(env)
    assert router.complete("s", "p").provider_id == "prov_a"
    assert router.complete("s", "p").provider_id == "prov_a"
    assert world.models() == ["model-a", "model-a"] and tracker.summary()["requests"] == 2


def test_only_explicitly_configured_providers_can_be_called(env, world):
    router, _ = make(env, order=("prov_a",))
    world.script["model-a"] = [_ServerError(503)]
    with pytest.raises(JanitorError):
        router.complete("s", "p")
    assert set(world.models()) == {"model-a"}                       # B and C are configured but not in the order
    with pytest.raises(ConfigError, match="no providers"):
        RoutedLLMClient(dict(LLM_CFG), SPECS, [], UsageTracker(env.state, 5, 5), env.state, FB)


# ---- permitted fallback ------------------------------------------------------------------------
@pytest.mark.parametrize("err", [_ServerError(500), _ServerError(502), _ServerError(503), _ServerError(504),
                                 ConnectionResetError("x"), TimeoutError("x"), urllib.error.URLError("x")])
def test_fallback_on_service_unavailability(env, world, err):
    world.script["model-a"] = [err]
    router, tracker = make(env)
    res = router.complete("s", "p")
    assert res.provider_id == "prov_b" and res.fallbacks == ("prov_a",)
    assert world.models() == ["model-a", "model-a", "model-b"]      # attempts_per_provider=2 on A, then B
    assert tracker.summary()["requests"] == 3                       # every attempt counted
    assert len(world.sleeps) == 1 and all(s <= 10 for s in world.sleeps)


def test_transient_error_then_success_stays_on_the_same_provider(env, world):
    world.script["model-a"] = [_ServerError(503), ok("{}")]
    router, tracker = make(env)
    assert router.complete("s", "p").provider_id == "prov_a"
    assert tracker.summary()["requests"] == 2 and not any(m == "model-b" for m in world.models())


def test_fallback_on_temporary_rate_limit_without_sleeping_and_with_cooldown_persisted(env, world):
    world.script["model-a"] = [_RateLimited(None, status=429, temporary=True)]
    router, tracker = make(env)
    res = router.complete("s", "p")
    assert res.provider_id == "prov_b"
    assert world.models() == ["model-a", "model-b"] and world.sleeps == []        # no waiting, no retry on a 429
    assert tracker.summary()["requests"] == 2
    store = ProviderStateStore(env.state)
    assert store.cooldown_remaining("prov_a") > 0 and not store.is_exhausted("prov_a")
    assert store.cooldown_remaining("prov_b") == 0
    # a later request (even in a new run) skips A while it cools down, without spending a request on it
    router2, _ = make(env)
    assert router2.complete("s", "p").provider_id == "prov_b"
    assert world.models() == ["model-a", "model-b", "model-b"]


def test_retry_after_header_sets_the_cooldown_within_bounds(env, world):
    world.script["model-a"] = [_RateLimited(30.0, status=429, temporary=True)]
    make(env)[0].complete("s", "p")
    assert 25 < ProviderStateStore(env.state).cooldown_remaining("prov_a") <= 30


def test_cooldown_state_never_contains_credentials_or_endpoints(env, world):
    world.script["model-a"] = [_RateLimited(None, status=429, temporary=True)]
    make(env)[0].complete("s", "p")
    blob = json.dumps(env.state.load())
    assert "prov_a" in blob and "provider_state" in blob
    assert not any(leak in blob for leak in LEAKS) and "example.com" not in blob


def test_fallback_flags_can_be_turned_off(env, world):
    world.script["model-a"] = [_ServerError(503)]
    router, _ = make(env, fb={"on_service_unavailable": False})
    with pytest.raises(JanitorError, match="fallback is disabled"):
        router.complete("s", "p")
    assert "model-b" not in world.models()
    world.calls.clear()
    world.script["model-a"] = [_RateLimited(None, status=429, temporary=True)]
    router2, _ = make(env, fb={"on_temporary_rate_limit": False})
    with pytest.raises(ProviderUnavailable, match="fallback is disabled"):
        router2.complete("s", "p")
    assert "model-b" not in world.models()


def test_all_providers_failing_transiently_ends_in_a_bounded_error(env, world):
    world.script["model-a"] = [_ServerError(503)]
    world.script["model-b"] = [_ServerError(502)]
    router, tracker = make(env)
    with pytest.raises(JanitorError) as ei:
        router.complete("s", "p")
    assert "prov_a: HTTP 503" in str(ei.value) and "prov_b: HTTP 502" in str(ei.value)
    assert len(world.calls) == 4 and tracker.summary()["requests"] == 4


def test_max_total_attempts_bounds_the_whole_request(env, world):
    world.script["model-a"] = [_ServerError(503)]
    world.script["model-b"] = [_ServerError(503)]
    router, tracker = make(env, order=("prov_a", "prov_b", "prov_c"), fb={"max_total_attempts": 3})
    with pytest.raises(JanitorError):
        router.complete("s", "p")
    assert len(world.calls) == 3 and tracker.summary()["requests"] == 3


# ---- no fallback ---------------------------------------------------------------------------------
NO_FALLBACK = {
    "http_401": JanitorError("LLM HTTP error 401"),
    "http_403": JanitorError("LLM HTTP error 403"),
    "http_402_billing": JanitorError("LLM HTTP error 402"),
    "http_400_invalid_model": JanitorError("LLM HTTP error 400"),
    "http_404_unknown_model": JanitorError("LLM HTTP error 404"),
    "http_422_malformed": JanitorError("LLM HTTP error 422"),
    "gemini_400": JanitorError("Gemini request failed (400)"),
    "hard_daily_quota": _RateLimited(None, hard=True, status=429),
    "billing_or_paid_quota_429": _RateLimited(None, non_temporary=True, status=429),
    "quota_error_worded_as_403": _RateLimited(None, status=403),
    "quota_error_worded_as_401": _RateLimited(None, status=401),
    "unparsable_response": ValueError("boom SECRET_RESPONSE_BODY"),
}


@pytest.mark.parametrize("name", sorted(NO_FALLBACK))
def test_no_fallback_for_non_permitted_failures_and_the_attempt_still_counts(env, world, name):
    world.script["model-a"] = [NO_FALLBACK[name]]
    router, tracker = make(env)
    with pytest.raises(JanitorError) as ei:
        router.complete("s", "p")
    assert world.models() == ["model-a"]                            # exactly one attempt, never the next provider
    assert tracker.summary()["requests"] == 1                       # the failed attempt counted
    assert not any(leak in str(ei.value) for leak in LEAKS)
    assert "model-b" not in world.models()


def test_hard_quota_marks_only_that_provider_and_not_the_global_budget(env, world):
    world.script["model-a"] = [_RateLimited(None, hard=True, status=429)]
    router, tracker = make(env)
    with pytest.raises(ProviderUnavailable, match="not falling back"):
        router.complete("s", "p")
    store = ProviderStateStore(env.state)
    assert store.is_exhausted("prov_a") and not store.is_exhausted("prov_b")
    assert not env.state.load().get("usage", {}).get("quota_exhausted")        # the global flag is untouched
    world.calls.clear()
    with pytest.raises(ProviderUnavailable, match="hard quota"):                # stays stopped, no request spent
        make(env)[0].complete("s", "p")
    assert world.calls == []


def test_one_providers_hard_quota_does_not_disable_an_unrelated_provider(env, world):
    world.script["model-a"] = [_RateLimited(None, hard=True, status=429)]
    with pytest.raises(ProviderUnavailable):
        make(env)[0].complete("s", "p")
    reviewer_side, _ = make(env, order=("prov_b",), role="reviewer")             # unrelated provider keeps working
    assert reviewer_side.complete("s", "p").provider_id == "prov_b"


def test_exhausted_state_resets_the_next_day(env, world):
    store = ProviderStateStore(env.state)
    store.mark_exhausted("prov_a", "hard_quota")
    st = env.state.load()
    st["provider_state"]["date"] = "2000-01-01"
    env.state.save(st)
    assert not store.is_exhausted("prov_a")


def test_prompt_failures_never_reach_the_network_or_the_budget(env, world):
    router, tracker = make(env)
    with pytest.raises(JanitorError, match="secret"):
        router.complete("s", "key=ghp_" + "a" * 36)
    with pytest.raises(JanitorError, match="limit"):
        router.complete("s", "x" * 5000)
    assert world.calls == [] and tracker.summary()["requests"] == 0


def test_missing_key_on_the_primary_does_not_silently_switch(env, world, monkeypatch):
    monkeypatch.delenv("KEY_A")
    with pytest.raises(ConfigError, match="KEY_A is not set"):
        make(env)[0].complete("s", "p")
    assert world.calls == []


# ---- global budgets -------------------------------------------------------------------------------
def test_per_run_budget_counts_retries_and_fallbacks_and_stops_every_provider(env, world):
    world.script["model-a"] = [_ServerError(503)]
    router, tracker = make(env, run=3)
    res = router.complete("s", "p")                                  # A, A, B = 3 attempts
    assert res.provider_id == "prov_b" and tracker.summary()["requests"] == 3
    with pytest.raises(BudgetExceeded, match="per-run") as ei:
        router.complete("s", "p")
    assert type(ei.value) is BudgetExceeded                          # a GLOBAL stop, not a provider-specific one
    with pytest.raises(BudgetExceeded, match="per-run"):
        make_other = RoutedLLMClient(dict(LLM_CFG), SPECS, ["prov_c"], tracker, env.state, FB)   # any provider, same tracker
        make_other.complete("s", "p")
    assert len(world.calls) == 3


def test_budget_exhausted_mid_fallback_stops_immediately(env, world):
    world.script["model-a"] = [_ServerError(503)]
    router, tracker = make(env, run=2)                               # exactly the two attempts on A
    with pytest.raises(BudgetExceeded, match="per-run"):
        router.complete("s", "p")
    assert world.models() == ["model-a", "model-a"]                  # B was never called
    assert tracker.summary()["requests"] == 2


def test_daily_budget_is_shared_across_providers_and_runs(env, world):
    router, _ = make(env, daily=3)
    router.complete("s", "p")
    other = RoutedLLMClient(dict(LLM_CFG), SPECS, ["prov_b"], UsageTracker(env.state, 3, 50), env.state, FB, role="reviewer")
    other.complete("s", "p")
    again, _ = make(env, daily=3)                                    # a new run on the same day
    again.complete("s", "p")
    with pytest.raises(BudgetExceeded, match="daily"):
        again.complete("s", "p")
    with pytest.raises(BudgetExceeded, match="daily"):
        other.complete("s", "p")
    assert len(world.calls) == 3


def test_failed_attempts_count_toward_both_budgets(env, world):
    world.script["model-a"] = [JanitorError("LLM HTTP error 401")]
    router, tracker = make(env, daily=2, run=2)
    for _ in range(2):
        with pytest.raises(JanitorError, match="401"):
            router.complete("s", "p")
    with pytest.raises(BudgetExceeded):
        router.complete("s", "p")
    assert tracker.summary()["requests"] == 2 and len(world.calls) == 2
    assert env.state.load()["usage"]["requests"] == 2                # persisted, so a new run starts from 2


def test_failed_attempts_persist_in_the_daily_counter(env, world):
    world.script["model-a"] = [_ServerError(503)]
    world.script["model-b"] = [_ServerError(503)]
    router, _ = make(env)
    with pytest.raises(JanitorError):
        router.complete("s", "p")
    assert env.state.load()["usage"]["requests"] == 4
    again, _ = make(env, daily=4)
    with pytest.raises(BudgetExceeded, match="daily"):
        again.complete("s", "p")


def test_global_quota_flag_from_the_single_client_blocks_every_provider(env, world):
    tracker = UsageTracker(env.state, 50, 50)
    tracker.mark_exhausted()
    router = RoutedLLMClient(dict(LLM_CFG), SPECS, ["prov_a", "prov_b"], tracker, env.state, FB)
    with pytest.raises(BudgetExceeded, match="exhausted"):
        router.complete("s", "p")
    assert world.calls == []


def test_no_unbounded_sleeps_or_retries(env, world):
    for m in ("model-a", "model-b", "model-c"):
        world.script[m] = [_ServerError(503)]
    router, tracker = make(env, order=("prov_a", "prov_b", "prov_c"),
                           fb={"attempts_per_provider": 5, "max_total_attempts": 20})
    with pytest.raises(JanitorError):
        router.complete("s", "p")
    assert len(world.calls) == 15 and max(world.sleeps) <= 10 and len(world.sleeps) == 12
    assert sum(world.sleeps) <= 12 * 10


# ---- real error paths (unmodified provider code, faked transport) ----------------------------------
def _http_error(code, body="", headers=None):
    return urllib.error.HTTPError("https://a.example.com/v1/chat/completions", code, "msg", headers or {},
                                  io.BytesIO(body.encode()))


@pytest.fixture
def http(env, monkeypatch):
    monkeypatch.setenv("KEY_A", KEY_A)
    monkeypatch.setenv("KEY_B", KEY_B)
    monkeypatch.setattr("time.sleep", lambda s: None)
    urls, errors = [], {}

    class Resp(io.BytesIO):
        def __enter__(self): return self
        def __exit__(self, *a): return False

    def urlopen(req, timeout):
        urls.append(req.full_url)
        err = errors.get(req.full_url.split("/")[2])
        if err is None:
            return Resp(json.dumps({"choices": [{"message": {"content": "{}"}}], "usage": {}}).encode())
        raise err() if callable(err) else err
    monkeypatch.setattr("urllib.request.urlopen", urlopen)
    return urls, errors


@pytest.mark.parametrize("make_err,fallback", [
    (lambda: _http_error(503, " ".join(LEAKS)), True),
    (lambda: _http_error(500, " ".join(LEAKS)), True),
    (lambda: _http_error(429, '{"error":"rate limit reached, retry shortly"}', {"Retry-After": "5"}), True),
    (lambda: _http_error(429, '{"error":"rate limit reached"} ' + " ".join(LEAKS)), True),
    (lambda: _http_error(429, '{"error":{"code":"insufficient_quota"}}'), False),
    (lambda: _http_error(429, "You exceeded your current quota, check your plan and billing details"), False),
    (lambda: _http_error(429, "Rate limit reached for requests per day (RPD)"), False),
    (lambda: _http_error(429, "tokens per day (TPD) limit reached"), False),
    (lambda: _http_error(429, "slow down", {"Retry-After": "86400"}), False),
    (lambda: _http_error(429, ""), False),                                                  # ambiguous: empty body
    (lambda: _http_error(429, "{}"), False),
    (lambda: _http_error(429, "Too many things happened"), False),
    (lambda: _http_error(429, '{"error":{"message":"quota exceeded"}}'), False),            # bare quota wording
    (lambda: _http_error(429, "request rejected", {"Retry-After": "not-a-number"}), False),
    (lambda: _http_error(429, "rate limit reached; payment method required"), False),        # mixed signals: fail closed
    (lambda: _http_error(429, "credit balance too low, rate limit"), False),
    (lambda: _http_error(429, "limit reached, upgrade your plan", {"Retry-After": "5"}), False),
    (lambda: _http_error(429, "request rejected", {"Retry-After": "5"}), True),              # explicit retryable header
    (lambda: _http_error(429, "Too Many Requests"), True),
    (lambda: _http_error(401, " ".join(LEAKS)), False),
    (lambda: _http_error(403, " ".join(LEAKS)), False),
    (lambda: _http_error(402, "payment required"), False),
    (lambda: _http_error(400, "model does not exist " + " ".join(LEAKS)), False),
    (lambda: _http_error(404, "no such model"), False),
    (lambda: _http_error(422, "malformed"), False),
])
def test_real_http_errors_are_classified_for_fallback(env, http, make_err, fallback):
    urls, errors = http
    errors["a.example.com"] = make_err
    router, tracker = make(env)
    if fallback:
        res = router.complete("s", "p")
        assert res.provider_id == "prov_b" and any("b.example.com" in u for u in urls)
    else:
        with pytest.raises(JanitorError) as ei:
            router.complete("s", "p")
        assert not any("b.example.com" in u for u in urls)
        assert not any(leak in str(ei.value) for leak in LEAKS)
        assert tracker.summary()["requests"] == 1
    assert not any(leak in json.dumps(env.state.load()) for leak in LEAKS)


def test_malformed_json_response_is_an_invalid_response_not_a_fallback(env, http, monkeypatch):
    urls, errors = http

    class Bad(io.BytesIO):
        def __enter__(self): return self
        def __exit__(self, *a): return False
    monkeypatch.setattr("urllib.request.urlopen", lambda req, timeout: (urls.append(req.full_url), Bad(b"not json " + b"SECRET_RESPONSE_BODY"))[1])
    router, tracker = make(env)
    with pytest.raises(JanitorError, match="invalid") as ei:
        router.complete("s", "p")
    assert urls == ["https://a.example.com/v1/chat/completions"] and tracker.summary()["requests"] == 1
    assert "SECRET_RESPONSE_BODY" not in str(ei.value)


class _SdkError(Exception):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code


@pytest.fixture
def sdk(env, monkeypatch):
    monkeypatch.setenv("KEY_B", KEY_B)
    monkeypatch.setenv("KEY_C", "c" * 24)
    monkeypatch.setattr("time.sleep", lambda s: None)
    outcomes, calls = {}, []                     # outcomes: model id -> queue of results / exceptions

    class FakeModels:
        def generate_content(self, **kw):
            calls.append(kw["model"])
            out = outcomes[kw["model"]].pop(0)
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
    return outcomes, calls


def _gem_ok():
    return types.SimpleNamespace(text="{}", usage_metadata=types.SimpleNamespace(prompt_token_count=1, candidates_token_count=1))


@pytest.mark.parametrize("err,fallback", [
    (_SdkError(503, "overloaded " + " ".join(LEAKS)), True),
    (_SdkError(500, "internal"), True),
    (_SdkError(429, "RESOURCE_EXHAUSTED: rate limit, please retry"), True),
    (_SdkError(429, "RESOURCE_EXHAUSTED: quota exceeded for metric ... limit per day"), False),
    (_SdkError(429, "RESOURCE_EXHAUSTED: Quota exceeded ... limit: 0, model: x"), False),
    (_SdkError(429, "RESOURCE_EXHAUSTED: Quota exceeded for metric ... Please retry in 20s"), True),
    (_SdkError(429, "RESOURCE_EXHAUSTED: Too Many Requests"), True),
    (_SdkError(429, "RESOURCE_EXHAUSTED: You exceeded your current quota, please check your plan and billing details"), False),
    (_SdkError(429, "RESOURCE_EXHAUSTED: billing account is not active"), False),
    (_SdkError(429, "RESOURCE_EXHAUSTED: payment required to continue"), False),
    (_SdkError(429, "RESOURCE_EXHAUSTED: your credit balance is too low"), False),
    (_SdkError(429, "RESOURCE_EXHAUSTED: insufficient quota"), False),
    (_SdkError(429, "RESOURCE_EXHAUSTED: paid tier quota exhausted"), False),
    (_SdkError(429, "RESOURCE_EXHAUSTED: rate limit hit, retry in 5s, check billing details"), False),   # mixed: fail closed
    (_SdkError(429, "RESOURCE_EXHAUSTED"), False),                                                     # ambiguous
    (_SdkError(429, "RESOURCE_EXHAUSTED: quota exceeded"), False),
    (_SdkError(429, "something went wrong " + " ".join(LEAKS)), False),
    (_SdkError(429, ""), False),
    (_SdkError(None, "RESOURCE_EXHAUSTED: rate limit, please retry"), False),                          # no 429 status: closed
    (_SdkError(401, "API key not valid " + " ".join(LEAKS)), False),
    (_SdkError(402, "payment required " + " ".join(LEAKS)), False),
    (_SdkError(403, "PERMISSION_DENIED: quota project billing " + " ".join(LEAKS)), False),
    (_SdkError(403, "RESOURCE_EXHAUSTED: rate limit, please retry"), False),
    (_SdkError(400, "FAILED_PRECONDITION: billing is not enabled " + " ".join(LEAKS)), False),
    (_SdkError(400, "INVALID_ARGUMENT: model not found"), False),
    (_SdkError(404, "models/x is not found"), False),
])
def test_gemini_sdk_errors_are_classified_for_fallback(env, sdk, err, fallback):
    outcomes, calls = sdk
    outcomes["model-c"] = [err, err]
    outcomes["model-d"] = [_gem_ok()]
    router, tracker = make(env, order=("prov_c", "prov_d"))
    if fallback:
        res = router.complete("s", "p")                              # the official SDK path serves both entries
        assert res.provider_id == "prov_d" and res.fallbacks == ("prov_c",)
        assert calls[0] == "model-c" and calls[-1] == "model-d"
        assert tracker.summary()["requests"] == len(calls)           # every attempt counted
    else:
        with pytest.raises(JanitorError) as ei:
            router.complete("s", "p")
        assert calls == ["model-c"] and tracker.summary()["requests"] == 1       # never reaches model-d
        assert not any(leak in str(ei.value) for leak in LEAKS)
    assert not any(leak in json.dumps(env.state.load()) for leak in LEAKS)


def test_single_provider_client_behaviour_is_unchanged_by_the_classification_additions(env, monkeypatch):
    """Legacy semantics: a plain 429 is retried with sleeping and then exhausts the day; nothing is re-routed."""
    monkeypatch.setenv("KEY_A", KEY_A)
    monkeypatch.setattr("time.sleep", lambda s: None)
    cfg = {**LLM_CFG, "provider": "openai_compatible", "model": "model-a", "api_key_env": "KEY_A", "base_url": "http://x"}
    client = LLMClient(cfg, UsageTracker(env.state, 10, 10))
    n = []
    monkeypatch.setattr(LLMClient, "_call", lambda self, s, p: (n.append(1), (_ for _ in ()).throw(_RateLimited(1.0, status=429)))[1])
    with pytest.raises(BudgetExceeded):
        client.complete("s", "p")
    assert len(n) == 3 and env.state.load()["usage"]["quota_exhausted"] is True


def test_single_provider_client_now_counts_a_failed_http_error_attempt(env, monkeypatch):
    monkeypatch.setenv("KEY_A", KEY_A)
    cfg = {**LLM_CFG, "provider": "openai_compatible", "model": "model-a", "api_key_env": "KEY_A", "base_url": "http://x"}
    tracker = UsageTracker(env.state, 10, 10)
    client = LLMClient(cfg, tracker)
    monkeypatch.setattr("urllib.request.urlopen", lambda req, timeout: (_ for _ in ()).throw(_http_error(401, " ".join(LEAKS))))
    with pytest.raises(JanitorError, match="401") as ei:
        client.complete("s", "p")
    assert tracker.summary()["requests"] == 1 and not any(leak in str(ei.value) for leak in LEAKS)


# ---- fail-closed 429 classification: regression tests -------------------------------------------------------------
from app.llm_client import classify_429  # noqa: E402


@pytest.mark.parametrize("text", [
    "You exceeded your current quota, please check your plan and billing details",
    "billing account is not active", "Billing is not enabled", "payment required", "Payment method declined",
    "credit balance is too low", "out of credits", "insufficient_quota", "Insufficient quota", "paid tier required",
    "subscription expired", "account balance exhausted", "limit per day", "requests per day (RPD)", "daily limit",
    "limit: 0, model: x", "tokens per day (TPD)", "upgrade your plan",
    "rate limit reached, retry in 5s, but check billing details",            # retryable wording + billing wording
])
def test_billing_payment_credit_quota_indicators_are_explicitly_non_temporary(text):
    assert classify_429(text, 429) == (True, False)
    assert classify_429(text.upper(), 429) == (True, False)
    assert classify_429(text, 429, retry_after=5.0) == (True, False)          # a Retry-After header cannot override it


@pytest.mark.parametrize("text,retry_after", [
    ("rate limit exceeded", None), ("Too Many Requests", None), ("Please retry in 20s", None),
    ("Quota exceeded for metric ... per minute", None), ("try again later", None), ("", 5.0), ("slow down", 30.0),
])
def test_clearly_retryable_responses_stay_temporary(text, retry_after):
    assert classify_429(text, 429, retry_after) == (False, True)


@pytest.mark.parametrize("text,status,retry_after", [
    ("", 429, None), ("{}", 429, None), ("quota exceeded", 429, None), ("RESOURCE_EXHAUSTED", 429, None),
    ("something went wrong", 429, None), ("rate limit, please retry", None, None), ("rate limit, please retry", 500, None),
    ("", 429, 0.0), ("", 429, -1.0), ("request rejected", 429, 0.0),
])
def test_ambiguous_responses_are_neither_temporary_nor_explicitly_hard(text, status, retry_after):
    assert classify_429(text, status, retry_after) == (False, False)


def test_an_unclassified_rate_limit_object_never_falls_back_and_leaves_no_provider_state(env, world):
    world.script["model-a"] = [_RateLimited(None, status=429)]                 # no explicit temporary signal
    router, tracker = make(env)
    with pytest.raises(ProviderUnavailable, match="unclassified"):
        router.complete("s", "p")
    assert world.models() == ["model-a"] and tracker.summary()["requests"] == 1
    store = ProviderStateStore(env.state)
    assert not store.is_exhausted("prov_a") and store.cooldown_remaining("prov_a") == 0     # no state, no hidden fallback
    assert not env.state.load().get("usage", {}).get("quota_exhausted")
    world.calls.clear()
    with pytest.raises(ProviderUnavailable, match="unclassified"):             # next request retries the SAME provider
        make(env)[0].complete("s", "p")
    assert world.models() == ["model-a"]


def test_explicit_temporary_signal_still_falls_back_and_bypasses_nothing(env, world):
    world.script["model-a"] = [_RateLimited(None, status=429, temporary=True)]
    res = make(env)[0].complete("s", "p")
    assert res.provider_id == "prov_b" and world.models() == ["model-a", "model-b"]


def test_a_temporary_flag_cannot_override_a_hard_or_non_temporary_signal(env, world):
    for rl in (_RateLimited(None, hard=True, status=429, temporary=True),
               _RateLimited(None, non_temporary=True, status=429, temporary=True)):
        world.calls.clear()
        world.script["model-a"] = [rl]
        with pytest.raises(ProviderUnavailable, match="not falling back"):
            make(env)[0].complete("s", "p")
        assert world.models() == ["model-a"]
        st = env.state.load()
        st.pop("provider_state", None)
        env.state.save(st)


@pytest.mark.parametrize("status", [401, 402, 403])
def test_auth_and_billing_statuses_never_fall_back_even_when_worded_as_temporary(env, world, status):
    world.script["model-a"] = [_RateLimited(None, status=status, temporary=True)]
    with pytest.raises(JanitorError):
        make(env)[0].complete("s", "p")
    assert world.models() == ["model-a"]


def test_global_budget_exhaustion_never_triggers_fallback_for_any_error_kind(env, world):
    for err in (_ServerError(503), _RateLimited(None, status=429, temporary=True)):
        world.calls.clear()
        world.script["model-a"] = [err]
        router, tracker = make(env, daily=100, run=1)
        try:
            router.complete("s", "p")                                    # consumes the single per-run request
        except JanitorError:
            pass
        n = len(world.calls)
        with pytest.raises(BudgetExceeded, match="per-run") as ei:
            router.complete("s", "p")
        assert type(ei.value) is BudgetExceeded and len(world.calls) == n    # no further attempt on ANY provider
        st = env.state.load()
        st.pop("provider_state", None)
        st["usage"] = {}
        env.state.save(st)
