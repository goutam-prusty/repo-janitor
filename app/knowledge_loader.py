"""Load only the global rules and the selected project's knowledge files."""
from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

GLOBAL_FILES = ("agent_rules.md", "security_rules.md", "coding_standards.md", "git_rules.md",
                "task_selection_rules.md")
# Which project files go into the prompt, in priority order. The rest stay on disk.
PROMPT_PROJECT_FILES = ("ALLOWED_TASKS.md", "RESTRICTED_AREAS.md", "CONTRIBUTION_GUIDELINES.md",
                        "TASK_PLAYBOOK.md", "TESTING_GUIDE.md")
PROJECT_FILES = ("PROJECT_OVERVIEW.md", "ARCHITECTURE.md", "TECH_STACK.md", "CONTRIBUTION_GUIDELINES.md",
                 "ALLOWED_TASKS.md", "RESTRICTED_AREAS.md", "TESTING_GUIDE.md", "COMMANDS.md", "TASK_PLAYBOOK.md")
_FENCE = r"```[a-zA-Z]*\n(.*?)```"


@dataclass
class Knowledge:
    global_text: str
    project_text: str
    restricted_globs: list[str]
    verified_globs: list[str]
    banner_disabled: bool

    def prompt_text(self, max_chars: int) -> str:
        text = self.global_text + "\n\n" + self.project_text
        return text if len(text) <= max_chars else text[:max_chars] + "\n[knowledge truncated]"


def missing_files(knowledge_dir: Path, project: str) -> list[str]:
    missing = [f"global/{f}" for f in GLOBAL_FILES if not (knowledge_dir / "global" / f).is_file()]
    missing += [f"projects/{project}/{f}" for f in PROJECT_FILES
                if not (knowledge_dir / "projects" / project / f).is_file()]
    return missing


def _fenced_after_heading(text: str, heading: str) -> list[str]:
    m = re.search(rf"{re.escape(heading)}[^\n]*\n(?:[^`]*?)" + _FENCE, text, re.S)
    if not m:
        return []
    return [ln.strip() for ln in m.group(1).splitlines() if ln.strip() and not ln.strip().startswith("#")]


def load_knowledge(knowledge_dir: Path, project: str, max_file_chars: int = 6000) -> Knowledge:
    gdir = knowledge_dir / "global"
    pdir = knowledge_dir / "projects" / project
    if not pdir.is_dir():
        raise FileNotFoundError(f"no knowledge base for project '{project}' at {pdir}")
    g = "\n\n".join(f"## GLOBAL: {f}\n{(gdir / f).read_text(encoding='utf-8')}"
                    for f in GLOBAL_FILES if (gdir / f).is_file())
    parts, restricted, verified, disabled = [], [], [], False
    for f in PROMPT_PROJECT_FILES:
        fp = pdir / f
        if not fp.is_file():
            continue
        txt = fp.read_text(encoding="utf-8")
        if f == "RESTRICTED_AREAS.md":
            restricted = _fenced_after_heading(txt, "RESTRICTED_PATH_GLOBS")
            verified = _fenced_after_heading(txt, "VERIFIED_COMMUNITY_PATH_GLOBS")
        if "AUTONOMOUS MODIFICATION DISABLED" in txt:
            disabled = True
        parts.append(f"## PROJECT {project}: {f}\n{txt[:max_file_chars]}")
    return Knowledge(g, "\n\n".join(parts), restricted, verified, disabled)


def update_knowledge_file(knowledge_dir: Path, project: str, filename: str, new_text: str) -> Path:
    """Manual (human) update helper used by the CLI. The agent never calls this."""
    if filename not in PROJECT_FILES:
        raise ValueError(f"{filename} is not a recognised knowledge file")
    target = knowledge_dir / "projects" / project / filename
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(new_text, encoding="utf-8")
    return target
