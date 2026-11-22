"""Validate LLM output (schema, limits, policy, secrets, commit message) before anything is applied."""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field

from .config import RepoConfig
from .errors import ProposalError
from .patch_manager import Edit, meaningfulness_problems, parse_edits
from .secret_scanner import scan_diff_added_lines, scan_text

COMMIT_RE = re.compile(r"^(fix|test|docs|refactor|chore|perf)(\([a-z0-9_./-]{1,30}\))?: [^\s].{3,68}[^.\s]$")
TYPES = ("fix", "test", "docs", "refactor", "chore", "perf")


@dataclass
class Proposal:
    decision: str
    reason: str = ""
    task: str = ""
    rationale: str = ""
    relevant_files: list[str] = field(default_factory=list)
    expected_behavior: str = ""
    edits: list[Edit] = field(default_factory=list)
    tests_to_run: list[str] = field(default_factory=list)
    risks: str = ""
    commit_message: str = ""


def extract_json(text: str) -> dict:
    t = text.strip()
    fence = re.match(r"^```(?:json)?\s*(.*?)\s*```$", t, re.S)
    if fence:
        t = fence.group(1)
    try:
        data = json.loads(t)
    except json.JSONDecodeError:
        start, end = t.find("{"), t.rfind("}")
        if start == -1 or end <= start:
            raise ProposalError("LLM response is not valid JSON") from None
        try:
            data = json.loads(t[start:end + 1])
        except json.JSONDecodeError:
            raise ProposalError("LLM response is not valid JSON") from None
    if not isinstance(data, dict):
        raise ProposalError("LLM response must be a JSON object")
    return data


def parse_proposal(text: str) -> Proposal:
    d = extract_json(text)
    decision = d.get("decision", "propose")
    if decision == "skip":
        return Proposal("skip", reason=str(d.get("reason", ""))[:500])
    if decision != "propose":
        raise ProposalError(f"unknown decision {decision!r}")
    for key in ("task", "rationale", "expected_behavior", "commit_message"):
        if not isinstance(d.get(key), str) or not d[key].strip():
            raise ProposalError(f"proposal is missing '{key}'")
    for key in ("relevant_files", "tests_to_run"):
        if not isinstance(d.get(key, []), list) or not all(isinstance(x, str) for x in d.get(key, [])):
            raise ProposalError(f"'{key}' must be a list of strings")
    msg = d["commit_message"].strip().split("\n")[0]
    return Proposal(
        decision="propose", task=d["task"].strip(), rationale=d["rationale"].strip(),
        relevant_files=list(d.get("relevant_files", [])), expected_behavior=d["expected_behavior"].strip(),
        edits=parse_edits(d.get("edits")), tests_to_run=list(d.get("tests_to_run", [])),
        risks=str(d.get("risks", "")).strip(), commit_message="\n".join([msg] + d["commit_message"].strip().split("\n")[1:]),
    )


def validate_proposal(p: Proposal, repo: RepoConfig, max_files: int) -> list[str]:
    """Static checks that need no filesystem access."""
    problems: list[str] = []
    paths = sorted({e.path for e in p.edits})
    if len(paths) > max_files:
        problems.append(f"touches {len(paths)} files, limit is {max_files}")
    unlisted = [x for x in paths if x not in {f.replace("\\", "/") for f in p.relevant_files}]
    if unlisted:
        problems.append(f"edits files not listed in relevant_files: {', '.join(unlisted)}")
    subject = p.commit_message.split("\n")[0]
    if not COMMIT_RE.match(subject):
        problems.append("commit subject must be a Conventional Commit (<=72 chars), e.g. 'fix: handle empty input'")
    for t in p.tests_to_run:
        if t not in repo.commands:
            problems.append(f"tests_to_run references non-allowlisted command '{t}'")
    only_docs = all(x.lower().endswith((".md", ".mdx", ".rst", ".txt")) for x in paths)
    if not only_docs and not [t for t in p.tests_to_run if t in repo.commands] and not repo.test_commands:
        problems.append("code change but no test command is available to validate it")
    texts = "\n".join([p.task, p.rationale, p.commit_message] + [e.replace + e.content for e in p.edits])
    if scan_text(texts):
        problems.append("proposal text contains a secret-like string")
    return problems


def validate_diff(diff: str, files: list[str], added: int, deleted: int, max_lines: int) -> list[str]:
    problems: list[str] = []
    if added + deleted > max_lines:
        problems.append(f"changes {added + deleted} lines, limit is {max_lines}")
    problems += meaningfulness_problems(diff, files)
    if scan_diff_added_lines(diff):
        problems.append("secret-like string in the diff")
    return problems
