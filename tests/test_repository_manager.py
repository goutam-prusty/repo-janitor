import pytest

from app.errors import SecurityError
from app.repository_manager import assert_allowlisted, pick_repository, validate_repository
from tests.conftest import sh


def test_valid_repository_passes(env):
    st = validate_repository(env.settings, env.settings.repositories[0])
    assert st.ok and st.branch == "main"


def test_missing_path_and_non_git_dir(env, tmp_path):
    repo = env.settings.repositories[0]
    repo.path = str(tmp_path / "nope")
    assert "does not exist" in validate_repository(env.settings, repo).problems[0]
    plain = tmp_path / "plain"
    plain.mkdir()
    repo.path = str(plain)
    assert not validate_repository(env.settings, repo).ok


def test_dirty_tree_is_reported(env):
    (env.work / "src" / "calc.py").write_text("changed by human\n")
    st = validate_repository(env.settings, env.settings.repositories[0])
    assert any("uncommitted" in p for p in st.problems) and st.dirty


def test_wrong_remote_reported_as_security_problem(env):
    sh("git", "remote", "set-url", "origin", "https://github.com/evil/dummy.git", cwd=env.work)
    st = validate_repository(env.settings, env.settings.repositories[0])
    assert any(p.startswith("security:") for p in st.problems)


def test_missing_knowledge_reported(env):
    repo = env.settings.repositories[0]
    repo.knowledge_dir = "nonexistent"
    assert any("knowledge" in p for p in validate_repository(env.settings, repo).problems)


def test_allowlist_rejects_unconfigured_directory(env, tmp_path):
    assert assert_allowlisted(env.settings, env.work).name == "dummy"
    with pytest.raises(SecurityError):
        assert_allowlisted(env.settings, tmp_path)


def test_rotation_is_fair_and_weighted(env):
    from app.config import RepoConfig
    s = env.settings
    mk = lambda n, w: RepoConfig(n, "", True, f"me/{n}", f"o/{n}", weight=w)
    s.repositories = [mk("a", 1), mk("b", 1), mk("c", 2)]
    rot: dict[str, int] = {}
    picks = []
    for _ in range(8):
        r = pick_repository(s, rot)
        rot[r.name] = rot.get(r.name, 0) + 1
        picks.append(r.name)
    assert picks.count("c") == 4 and picks.count("a") == 2 and picks.count("b") == 2
    assert pick_repository(s, rot, only="b").name == "b"
    s.repositories[0].enabled = s.repositories[1].enabled = s.repositories[2].enabled = False
    assert pick_repository(s, rot) is None
