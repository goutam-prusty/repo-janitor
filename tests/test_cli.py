import json

import pytest

from app import main as cli
from tests.conftest import FakeLLM, good_proposal


def _args(env, *a):
    return ["--config", str(env.cfgdir / "settings.yaml"), *a]


def test_validate_and_list(env, capsys):
    assert cli.main(_args(env, "--validate-config")) == 0
    assert "knowledge=complete" in capsys.readouterr().out
    assert cli.main(_args(env, "--list-repositories")) == 0
    assert "status: OK" in capsys.readouterr().out


def test_status_stop_resume_and_usage(env, capsys):
    assert cli.main(_args(env, "--stop")) == 0
    assert env.state.stop_requested()
    cli.main(_args(env, "--status"))
    assert "ACTIVE" in capsys.readouterr().out
    cli.main(_args(env, "--resume"))
    assert not env.state.stop_requested()
    capsys.readouterr()
    cli.main(_args(env, "--show-usage"))
    assert json.loads(capsys.readouterr().out)["daily_budget"] == 40


def test_dry_run_command_end_to_end(env, monkeypatch, capsys):
    monkeypatch.setattr(cli, "make_runner", lambda s, echo=print: env.runner(FakeLLM(good_proposal())))
    assert cli.main(_args(env, "--dry-run")) == 0
    assert "dry_run" in capsys.readouterr().out
    cli.main(_args(env, "--summary"))
    assert "dummy" in capsys.readouterr().out


def test_confirm_push_requires_typed_yes(env, monkeypatch, capsys):
    monkeypatch.setattr("builtins.input", lambda _: "no")
    assert cli.main(_args(env, "--confirm-push", "dummy")) == 1
    assert "confirmed_pushes" not in env.state.load()
    monkeypatch.setattr("builtins.input", lambda _: "yes")
    assert cli.main(_args(env, "--confirm-push", "dummy")) == 0
    assert env.state.load()["confirmed_pushes"]["dummy"]["fork"] == "me/dummy"
    assert cli.main(_args(env, "--confirm-push", "nope")) == 2


def test_invalid_config_returns_error_code(env, capsys):
    (env.cfgdir / "settings.yaml").write_text("security: {scan_secrets: false}\n")
    assert cli.main(_args(env, "--status")) == 2
    assert "scan_secrets" in capsys.readouterr().err


def test_dotenv_loader_does_not_override_existing(tmp_path, monkeypatch):
    (tmp_path / ".env").write_text("A_KEY=from_file\nB_KEY='quoted'\n# c\n")
    monkeypatch.setenv("A_KEY", "from_env")
    monkeypatch.delenv("B_KEY", raising=False)
    cli.load_dotenv(tmp_path / ".env")
    import os
    assert os.environ["A_KEY"] == "from_env" and os.environ["B_KEY"] == "quoted"
