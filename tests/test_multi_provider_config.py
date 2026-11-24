"""Strict validation of llm.providers / llm.routing / llm.reviewer, and backward compatibility of the defaults."""
from pathlib import Path

import pytest
import yaml

from app.config import load_settings
from app.errors import ConfigError
from app.llm_client import LLMClient, UsageTracker
from app.llm_router import RoutedLLMClient, build_generator

ROOT = Path(__file__).resolve().parent.parent


def gem(pid="gem", **kw):
    return {"id": pid, "provider": "gemini", "model": "model-gem", "api_key_env": "KEY_GEM", **kw}


def compat(pid="cmp", **kw):
    return {"id": pid, "provider": "openai_compatible", "model": "model-cmp", "api_key_env": "KEY_CMP",
            "base_url": "https://llm.example.com/v1", **kw}


def load(tmp_path, llm=None, **extra):
    d = tmp_path / "root" / "config"
    d.mkdir(parents=True, exist_ok=True)
    (d / "settings.yaml").write_text(yaml.safe_dump({"llm": llm or {}, **extra}))
    (d / "repositories.yaml").write_text(yaml.safe_dump({"repositories": []}))
    return load_settings(d / "settings.yaml")


def rejected(tmp_path, llm, match):
    with pytest.raises(ConfigError, match=match):
        load(tmp_path, llm)


# ---- defaults and backward compatibility ---------------------------------------------------
def test_routing_and_reviewer_are_disabled_by_default(tmp_path):
    s = load(tmp_path)
    assert s.routing_enabled is False and s.reviewer_enabled is False
    assert s.provider_specs == {}
    assert s.get("llm", "allow_paid_models") is False


def test_existing_single_provider_config_loads_unchanged_and_builds_the_plain_client(tmp_path, monkeypatch):
    s = load(tmp_path, {"provider": "openai_compatible", "model": "m", "base_url": "http://x", "api_key_env": "OLD_KEY"})
    monkeypatch.setenv("OLD_KEY", "k" * 20)
    from app.state import State
    state = State(s.state_dir)
    client = build_generator(s, state, UsageTracker(state, 5, 3))
    assert type(client) is LLMClient                          # exactly the pre-existing client, no router involved
    assert client.cfg["model"] == "m" and client.cfg["base_url"] == "http://x"   # legacy base_url is not re-validated


def test_enabling_routing_builds_the_router(tmp_path, monkeypatch):
    s = load(tmp_path, {"providers": [gem(), compat()], "routing": {"enabled": True, "order": ["gem", "cmp"]}})
    monkeypatch.setenv("KEY_GEM", "k" * 20)
    from app.state import State
    state = State(s.state_dir)
    assert isinstance(build_generator(s, state, UsageTracker(state, 5, 3)), RoutedLLMClient)
    monkeypatch.delenv("KEY_GEM")
    with pytest.raises(ConfigError, match="KEY_GEM is not set"):
        build_generator(s, state, UsageTracker(state, 5, 3))


def test_multiple_providers_are_parsed_as_given(tmp_path):
    s = load(tmp_path, {"providers": [gem(), compat()]})
    assert list(s.provider_specs) == ["gem", "cmp"]
    assert s.provider_specs["gem"].family == "gemini"
    assert s.provider_specs["cmp"].family == "openai_compatible:llm.example.com"
    assert s.provider_specs["cmp"].api_key_env == "KEY_CMP"


def test_example_config_is_valid_and_keeps_everything_disabled():
    s = load_settings(ROOT / "config" / "settings.example.yaml", ROOT / "config" / "repositories.example.yaml")
    assert s.routing_enabled is False and s.reviewer_enabled is False and s.provider_specs == {}
    text = (ROOT / "config" / "settings.example.yaml").read_text()
    assert "REPLACE_WITH_MODEL_ID" in text and "free" in text.lower() and "verify" in text.lower()


def test_commented_example_providers_are_valid_but_placeholders_cannot_be_enabled(tmp_path):
    text = (ROOT / "config" / "settings.example.yaml").read_text()
    block = [ln[4:] for ln in text.splitlines() if ln.startswith("  # ") and ln[4:].startswith(("providers:", "  - id", "    "))]
    sample = yaml.safe_load("\n".join(b[0:] if b.startswith("providers:") else b for b in block))
    providers = sample["providers"]
    assert {p["id"] for p in providers} == {"gemini_main", "compat_secondary"}
    s = load(tmp_path, {"providers": providers})                                     # valid while unused
    assert all(p.model.startswith("REPLACE_WITH_") for p in s.provider_specs.values())
    rejected(tmp_path, {"providers": providers, "routing": {"enabled": True, "order": ["gemini_main"]}}, "placeholder")
    rejected(tmp_path, {"providers": providers, "reviewer": {"enabled": True, "providers": ["compat_secondary"]}},
             "placeholder")


def test_env_example_has_only_placeholders():
    for line in (ROOT / ".env.example").read_text().splitlines():
        if "=" in line and not line.lstrip().startswith("#"):
            assert line.split("=", 1)[1].strip() == "", line
        if line.lstrip().startswith("#") and "=" in line:
            assert line.split("=", 1)[1].strip() == "", line


# ---- provider entries ----------------------------------------------------------------------
def test_duplicate_provider_ids_rejected(tmp_path):
    rejected(tmp_path, {"providers": [gem("same"), compat("same")]}, "duplicate provider id")


def test_missing_or_blank_model_rejected(tmp_path):
    rejected(tmp_path, {"providers": [{**gem(), "model": ""}]}, "model is missing")
    bad = gem()
    del bad["model"]
    rejected(tmp_path, {"providers": [bad]}, "model is missing")


def test_model_with_odd_characters_rejected(tmp_path):
    rejected(tmp_path, {"providers": [gem(model="m; rm -rf /")]}, "unsupported characters")


@pytest.mark.parametrize("ptype", ["openai", "anthropic", "", None, 7])
def test_invalid_provider_type_rejected(tmp_path, ptype):
    rejected(tmp_path, {"providers": [{**gem(), "provider": ptype}]}, "provider must be one of")


@pytest.mark.parametrize("env", ["AIzaSyAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA", "lowercase_name", "HAS-DASH", "HAS SPACE", "",
                                 "1STARTS_WITH_DIGIT", "AKIAIOSFODNN7EXAMPLE", "A" * 65, None, 5])
def test_invalid_env_var_names_rejected(tmp_path, env):
    rejected(tmp_path, {"providers": [{**gem(), "api_key_env": env}]}, "environment variable NAME")


@pytest.mark.parametrize("env", ["GITHUB_TOKEN", "GH_TOKEN"])
def test_other_credentials_cannot_be_used_as_an_llm_key(tmp_path, env):
    rejected(tmp_path, {"providers": [{**gem(), "api_key_env": env}]}, "different credential")


def test_the_configured_github_token_variable_is_also_protected(tmp_path):
    with pytest.raises(ConfigError, match="different credential"):
        load(tmp_path, {"providers": [{**gem(), "api_key_env": "MY_GH"}]}, github={"token_env": "MY_GH"})


@pytest.mark.parametrize("url,why", [
    ("ftp://llm.example.com/v1", "scheme"), ("file:///etc/passwd", "scheme"), ("llm.example.com/v1", "scheme"),
    ("//llm.example.com/v1", "scheme"), ("https://", "host"), ("https://user:pw@llm.example.com/v1", "credentials"),
    ("https://llm.example.com/v1?key=abc", "query"), ("https://llm.example.com/v1#x", "query"),
    ("https://llm.example.com:99999/v1", "well-formed"), ("https://llm .example.com/v1", "whitespace"),
    ("https://llm.example.com\\v1", "whitespace"), (" https://llm.example.com/v1", "whitespace"),
    ("http://llm.example.com/v1", "https"), ("http://192.168.1.20:8080/v1", "https"), ("http://10.0.0.5/v1", "https"),
    ("http://localhost.evil.com/v1", "https"), ("http://127.0.0.1.evil.com/v1", "https"),
])
def test_malformed_or_insecure_endpoints_rejected(tmp_path, url, why):
    rejected(tmp_path, {"providers": [compat(base_url=url)]}, f"base_url .*{why}")


@pytest.mark.parametrize("url", ["https://llm.example.com/v1", "https://llm.example.com:8443/v1/", "http://localhost:11434/v1",
                                 "http://127.0.0.1:8080/v1", "http://[::1]:8080/v1", "http://127.1.2.3/v1"])
def test_https_remote_and_loopback_http_endpoints_accepted(tmp_path, url):
    s = load(tmp_path, {"providers": [compat(base_url=url)]})
    assert s.provider_specs["cmp"].base_url == url.rstrip("/")


def test_openai_compatible_requires_an_endpoint_and_gemini_forbids_one(tmp_path):
    bad = compat()
    del bad["base_url"]
    rejected(tmp_path, {"providers": [bad]}, "required for openai_compatible")
    rejected(tmp_path, {"providers": [gem(base_url="https://elsewhere.example.com")]}, "empty for gemini")


@pytest.mark.parametrize("key", ["api_key", "token", "secret", "allow_paid_models", "bearer"])
def test_unknown_entry_keys_rejected_and_credentials_in_yaml_called_out(tmp_path, key):
    with pytest.raises(ConfigError, match=f"unknown key '{key}'"):
        load(tmp_path, {"providers": [{**gem(), key: "value"}]})
    if key in ("api_key", "token", "secret"):
        rejected(tmp_path, {"providers": [{**gem(), key: "v"}]}, "never go in YAML")


def test_one_key_variable_cannot_be_shared_between_different_endpoints(tmp_path):
    rejected(tmp_path, {"providers": [gem(), compat(api_key_env="KEY_GEM")]}, "already used by a different provider")
    # same vendor/endpoint sharing a variable is fine
    load(tmp_path, {"providers": [compat("a"), compat("b", model="other-model")]})


def test_provider_count_is_bounded(tmp_path):
    rejected(tmp_path, {"providers": [compat(f"p{i}", api_key_env=f"K{i}") for i in range(9)]}, "at most 8")


def test_providers_must_be_a_list_of_mappings(tmp_path):
    rejected(tmp_path, {"providers": "gemini"}, "must be a list")
    rejected(tmp_path, {"providers": ["gemini"]}, "must be a mapping")


# ---- routing ----------------------------------------------------------------------------------
def routing(**over):
    return {"providers": [gem(), compat()], "routing": {"enabled": True, "order": ["gem", "cmp"], **over}}


def test_valid_routing_loads(tmp_path):
    s = load(tmp_path, routing())
    assert s.routing_enabled and s.get("llm", "routing", "order") == ["gem", "cmp"]
    assert s.get("llm", "routing", "fallback", "on_service_unavailable") is True      # permitted fallbacks default on


def test_routing_needs_an_order_of_known_unique_providers(tmp_path):
    rejected(tmp_path, {"providers": [gem()], "routing": {"enabled": True}}, "at least one provider id")
    rejected(tmp_path, routing(order=["gem", "ghost"]), "unknown provider id 'ghost'")
    rejected(tmp_path, routing(order=["gem", "gem"]), "twice")
    rejected(tmp_path, routing(order="gem"), "list of provider ids")


@pytest.mark.parametrize("flag", ["on_auth_error", "on_quota_exhausted", "on_billing_error", "on_invalid_request",
                                  "on_budget_exhausted", "on_anything", "always"])
def test_fallback_policies_beyond_the_two_permitted_ones_are_rejected(tmp_path, flag):
    rejected(tmp_path, routing(fallback={flag: True}), "not a permitted fallback policy")


@pytest.mark.parametrize("fb", [{"on_service_unavailable": "yes"}, {"on_temporary_rate_limit": 1},
                                {"attempts_per_provider": 0}, {"attempts_per_provider": 6}, {"attempts_per_provider": True},
                                {"attempts_per_provider": 1.5}, {"max_total_attempts": 0}, {"max_total_attempts": 21},
                                {"rate_limit_cooldown_seconds": 0}, {"rate_limit_cooldown_seconds": 3601}])
def test_invalid_fallback_values_rejected(tmp_path, fb):
    rejected(tmp_path, routing(fallback=fb), "llm.routing.fallback")


@pytest.mark.parametrize("bad", [{"routing": {"enabled": "true"}}, {"routing": {"unknown": 1}}, {"routing": None},
                                 {"routing": []}, {"reviewer": None}, {"reviewer": {"unknown": 1}},
                                 {"reviewer": {"enabled": 1}}])
def test_malformed_sections_rejected(tmp_path, bad):
    with pytest.raises(ConfigError):
        load(tmp_path, {"providers": [gem()], **bad})


def test_paid_models_flag_stays_a_mandatory_false_with_routing_configured(tmp_path):
    rejected(tmp_path, {**routing(), "allow_paid_models": True}, "paid")


# ---- reviewer ---------------------------------------------------------------------------------
def test_valid_reviewer_loads_with_or_without_routing(tmp_path):
    s = load(tmp_path, {"providers": [gem(), compat()], "reviewer": {"enabled": True, "providers": ["cmp"]}})
    assert s.reviewer_enabled and not s.routing_enabled


def test_reviewer_needs_known_unique_candidates(tmp_path):
    base = {"providers": [gem()]}
    rejected(tmp_path, {**base, "reviewer": {"enabled": True}}, "at least one provider id")
    rejected(tmp_path, {**base, "reviewer": {"enabled": True, "providers": ["ghost"]}}, "unknown provider id")
    rejected(tmp_path, {**base, "reviewer": {"enabled": True, "providers": ["gem", "gem"]}}, "twice")


@pytest.mark.parametrize("over", [{"max_tokens": 0}, {"max_tokens": 4001}, {"max_tokens": "800"}, {"max_diff_chars": 10},
                                  {"max_diff_chars": 100001}, {"max_diff_chars": True}])
def test_reviewer_limits_validated(tmp_path, over):
    rejected(tmp_path, {"providers": [gem()], "reviewer": {"enabled": True, "providers": ["gem"], **over}},
             "llm.reviewer")
