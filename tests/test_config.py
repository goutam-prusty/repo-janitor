import pytest
import yaml

from app.config import load_settings
from app.errors import ConfigError


def _write(tmp_path, settings=None, repos=None):
    (tmp_path / "root" / "config").mkdir(parents=True, exist_ok=True)
    d = tmp_path / "root" / "config"
    (d / "settings.yaml").write_text(yaml.safe_dump(settings or {}))
    (d / "repositories.yaml").write_text(yaml.safe_dump(repos or {"repositories": []}))
    return d / "settings.yaml"


def test_defaults_load_and_default_mode_is_dry_run(tmp_path):
    s = load_settings(_write(tmp_path))
    assert s.mode == "dry_run"
    assert s.get("scheduler", "enabled") is False
    assert s.get("git", "automatic_push") is False


@pytest.mark.parametrize("section,key", [("security", "scan_secrets"), ("security", "reject_dirty_worktrees"),
                                         ("security", "forbid_workflow_changes"), ("git", "verify_remote"),
                                         ("git", "forbid_force_push"), ("security", "repository_allowlist_only")])
def test_security_switches_cannot_be_disabled(tmp_path, section, key):
    with pytest.raises(ConfigError, match=key):
        load_settings(_write(tmp_path, {section: {key: False}}))


def test_paid_models_cannot_be_allowed(tmp_path):
    with pytest.raises(ConfigError, match="paid"):
        load_settings(_write(tmp_path, {"llm": {"allow_paid_models": True}}))


def test_more_than_five_repositories_rejected(tmp_path):
    repos = [{"name": f"r{i}", "path": "", "fork": f"me/r{i}", "upstream": f"o/r{i}"} for i in range(6)]
    with pytest.raises(ConfigError, match="at most 5"):
        load_settings(_write(tmp_path, repos={"repositories": repos}))


def test_fork_equal_to_upstream_rejected(tmp_path):
    with pytest.raises(ConfigError, match="differ"):
        load_settings(_write(tmp_path, repos={"repositories": [{"name": "a", "path": "", "fork": "o/a", "upstream": "o/a"}]}))


def test_shell_interpreter_command_rejected(tmp_path):
    repo = {"name": "a", "path": "", "fork": "me/a", "upstream": "o/a", "commands": {"x": {"argv": ["bash", "-c", "ls"]}}}
    with pytest.raises(ConfigError, match="shell"):
        load_settings(_write(tmp_path, repos={"repositories": [repo]}))


def test_command_cwd_must_stay_inside_repo(tmp_path):
    repo = {"name": "a", "path": "", "fork": "me/a", "upstream": "o/a", "commands": {"x": {"argv": ["ls"], "cwd": "../.."}}}
    with pytest.raises(ConfigError, match="cwd"):
        load_settings(_write(tmp_path, repos={"repositories": [repo]}))


def test_api_key_value_instead_of_env_name_rejected(tmp_path):
    with pytest.raises(ConfigError, match="NAME"):
        load_settings(_write(tmp_path, {"llm": {"api_key_env": "AIzaSyAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"}}))


def test_enabled_repo_needs_allowed_paths(tmp_path):
    repo = {"name": "a", "path": "/x", "enabled": True, "fork": "me/a", "upstream": "o/a"}
    with pytest.raises(ConfigError, match="allowed_paths"):
        load_settings(_write(tmp_path, repos={"repositories": [repo]}))


def test_enabled_repo_with_pending_licence_review_rejected(tmp_path):
    repo = {"name": "a", "path": "/x", "enabled": True, "fork": "me/a", "upstream": "o/a",
            "allowed_paths": ["docs/**"], "require_compliance_review": True}
    with pytest.raises(ConfigError, match="compliance"):
        load_settings(_write(tmp_path, repos={"repositories": [repo]}))


def test_example_configs_are_valid_and_everything_is_disabled():
    from pathlib import Path
    root = Path(__file__).resolve().parent.parent
    s = load_settings(root / "config" / "settings.example.yaml", root / "config" / "repositories.example.yaml")
    assert len(s.repositories) == 5 and not any(r.enabled for r in s.repositories)
    assert {r.name for r in s.repositories} == {"ragflow", "anythingllm", "onyx", "dify", "open-webui"}
    assert all(r.require_compliance_review for r in s.repositories if r.name in ("dify", "open-webui"))
