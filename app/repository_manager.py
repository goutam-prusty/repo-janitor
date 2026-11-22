"""Repository allowlist, validation and fair rotation."""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from .config import RepoConfig, Settings
from .errors import SecurityError
from .git_manager import GitManager
from .knowledge_loader import missing_files


@dataclass
class RepoStatus:
    repo: RepoConfig
    root: Path | None = None
    problems: list[str] = field(default_factory=list)
    branch: str = ""
    dirty: bool = False

    @property
    def ok(self) -> bool:
        return not self.problems


def resolve_path(repo: RepoConfig) -> Path:
    return Path(repo.path).expanduser()


def assert_allowlisted(settings: Settings, path: Path) -> RepoConfig:
    """The agent may only act on directories that are configured repositories."""
    target = Path(path).expanduser().resolve()
    for r in settings.repositories:
        if resolve_path(r).resolve() == target:
            return r
    raise SecurityError(f"{path} is not one of the configured repositories")


def validate_repository(settings: Settings, repo: RepoConfig, require_clean: bool = True,
                        require_knowledge: bool = True) -> RepoStatus:
    st = RepoStatus(repo)
    p = resolve_path(repo)
    if not repo.path or not p.is_dir():
        st.problems.append(f"path does not exist: {repo.path!r}")
        return st
    st.root = p.resolve()
    git = GitManager(st.root)
    try:
        if not git.is_repo():
            st.problems.append("not a git working tree")
            return st
        if git.toplevel() != st.root:
            st.problems.append("configured path is not the repository top level")
        git.verify_remotes(repo.fork, repo.upstream, settings.get("git", "remote_name"),
                           settings.get("git", "upstream_remote_name"))
        st.branch = git.current_branch()
        if not st.branch:
            st.problems.append("detached HEAD")
        st.dirty = not git.is_clean()
        if st.dirty and require_clean:
            st.problems.append("working tree has uncommitted changes (never overwritten)")
    except SecurityError as e:
        st.problems.append(f"security: {e}")
    except Exception as e:  # git missing, corrupt repo ...
        st.problems.append(f"git error: {e}")
    if require_knowledge:
        miss = missing_files(settings.knowledge_dir, repo.knowledge_dir)
        if miss:
            st.problems.append(f"missing knowledge files: {', '.join(miss[:3])}{'…' if len(miss) > 3 else ''}")
    return st


def pick_repository(settings: Settings, rotation: dict[str, int], only: str | None = None) -> RepoConfig | None:
    """Weighted fair rotation: lowest (runs / weight) first, config order breaks ties."""
    candidates = [r for r in settings.repositories if r.enabled]
    if only:
        candidates = [r for r in candidates if r.name == only]
    if not candidates:
        return None
    return min(candidates, key=lambda r: (rotation.get(r.name, 0) / r.weight, settings.repositories.index(r)))
