import subprocess

import pytest

from app.errors import JanitorError, SecurityError
from app.git_manager import GitManager, Identity, parse_github_url
from tests.conftest import FORK, UPSTREAM, sh


@pytest.mark.parametrize("url,expected", [
    ("https://github.com/me/dummy.git", ("me", "dummy")), ("https://github.com/me/dummy", ("me", "dummy")),
    ("git@github.com:me/dummy.git", ("me", "dummy")), ("ssh://git@github.com/me/dummy.git", ("me", "dummy")),
    ("https://user@github.com/me/dummy.git", ("me", "dummy"))])
def test_parse_github_urls(url, expected):
    assert parse_github_url(url) == expected


@pytest.mark.parametrize("url", ["https://evil.com/me/dummy.git", "https://github.com.evil.com/me/x.git",
                                 "file:///tmp/x", "/local/path", "https://github.com/me"])
def test_non_github_urls_rejected(url):
    with pytest.raises(SecurityError):
        parse_github_url(url)


def test_verify_remotes_accepts_configured_fork(env):
    GitManager(env.work).verify_remotes(FORK, UPSTREAM)


def test_verify_remotes_rejects_wrong_owner(env):
    sh("git", "remote", "set-url", "origin", "https://github.com/someone-else/dummy.git", cwd=env.work)
    with pytest.raises(SecurityError, match="expected the authorised fork"):
        GitManager(env.work).verify_remotes(FORK, UPSTREAM)


def test_verify_remotes_rejects_origin_equal_upstream(env):
    sh("git", "remote", "set-url", "origin", f"https://github.com/{UPSTREAM}.git", cwd=env.work)
    with pytest.raises(SecurityError):
        GitManager(env.work).verify_remotes(UPSTREAM, UPSTREAM)


def test_verify_remotes_rejects_evil_pushurl(env):
    sh("git", "config", "remote.origin.pushurl", f"https://github.com/{UPSTREAM}.git", cwd=env.work)
    with pytest.raises(SecurityError, match="pushurl"):
        GitManager(env.work).verify_remotes(FORK, UPSTREAM)


def test_verify_remotes_rejects_wrong_upstream_remote(env):
    sh("git", "remote", "set-url", "upstream", "https://github.com/other/thing.git", cwd=env.work)
    with pytest.raises(SecurityError, match="upstream remote"):
        GitManager(env.work).verify_remotes(FORK, UPSTREAM)


def test_dirty_tree_and_untracked_detected(env):
    g = GitManager(env.work)
    assert g.is_clean()
    (env.work / "new.txt").write_text("x")
    assert not g.is_clean()


def _commit_on_branch(env, branch):
    g = GitManager(env.work)
    g.create_branch(branch)
    (env.work / "docs" / "guide.md").write_text("# Guide\n\nchanged\n")
    g.stage(["docs/guide.md"])
    g.commit("docs: tweak guide", Identity("Repo Janitor Bot", "bot@example.com"), trailer="Automated-by: repo-janitor")
    return g


def test_commit_uses_automation_identity_and_trailer(env):
    _commit_on_branch(env, "repo-janitor/x")
    log = sh("git", "log", "-1", "--format=%an|%ae|%cn|%B", cwd=env.work)
    assert log.startswith("Repo Janitor Bot|bot@example.com|Repo Janitor Bot|docs: tweak guide")
    assert "Automated-by: repo-janitor" in log


def test_push_goes_to_fork_branch_only(env):
    g = _commit_on_branch(env, "repo-janitor/x")
    assert g.push_branch("repo-janitor/x", FORK, UPSTREAM, "repo-janitor/", "main") == "pushed"
    branches = sh("git", "branch", "--list", cwd=env.bare)
    assert "repo-janitor/x" in branches
    assert sh("git", "rev-parse", "main", cwd=env.bare) == sh("git", "rev-parse", "main", cwd=env.work)


def test_push_refuses_default_branch_and_wrong_prefix(env):
    g = GitManager(env.work)
    with pytest.raises(SecurityError):
        g.push_branch("main", FORK, UPSTREAM, "repo-janitor/", "main")
    g2 = _commit_on_branch(env, "feature/other")
    with pytest.raises(SecurityError, match="must start with"):
        g2.push_branch("feature/other", FORK, UPSTREAM, "repo-janitor/", "main")


def test_push_refuses_when_remote_mismatch(env):
    g = _commit_on_branch(env, "repo-janitor/x")
    sh("git", "remote", "set-url", "origin", "https://github.com/evil/dummy.git", cwd=env.work)
    with pytest.raises(SecurityError):
        g.push_branch("repo-janitor/x", FORK, UPSTREAM, "repo-janitor/", "main")


def test_push_never_forces_non_fast_forward(env):
    g = _commit_on_branch(env, "repo-janitor/x")
    g.push_branch("repo-janitor/x", FORK, UPSTREAM, "repo-janitor/", "main")
    sh("git", "reset", "--hard", "HEAD~1", cwd=env.work)
    (env.work / "docs" / "other.md").write_text("diverged\n")
    g.stage(["docs/other.md"])
    g.commit("docs: diverge", Identity("b", "b@example.com"))
    with pytest.raises(JanitorError, match="push failed"):
        g.push_branch("repo-janitor/x", FORK, UPSTREAM, "repo-janitor/", "main")


@pytest.mark.parametrize("name", ["bad name", "a..b", "-rf", "x.lock", ""])
def test_unsafe_branch_names_rejected(env, name):
    with pytest.raises(SecurityError):
        GitManager(env.work).create_branch(name)


def test_numstat_counts_new_files(env):
    (env.work / "src" / "new.py").write_text("a = 1\nb = 2\n")
    added, deleted, files = GitManager(env.work).numstat()
    assert (added, deleted, files) == (2, 0, ["src/new.py"])
