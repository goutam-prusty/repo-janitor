"""Detect likely secrets in text (prompts, diffs) and redact them for logs."""
from __future__ import annotations

import fnmatch
import re
from dataclasses import dataclass

PATTERNS: dict[str, re.Pattern[str]] = {
    "github_token": re.compile(r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{30,}\b"),
    "github_fine_grained": re.compile(r"\bgithub_pat_[A-Za-z0-9_]{40,}\b"),
    "google_api_key": re.compile(r"\bAIza[0-9A-Za-z_\-]{35}\b"),
    "openai_style_key": re.compile(r"\bsk-[A-Za-z0-9_\-]{20,}\b"),
    "anthropic_key": re.compile(r"\bsk-ant-[A-Za-z0-9_\-]{20,}\b"),
    "aws_access_key": re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b"),
    "slack_token": re.compile(r"\bxox[abprs]-[A-Za-z0-9\-]{10,}\b"),
    "private_key_block": re.compile(r"-----BEGIN (?:RSA |EC |DSA |OPENSSH |PGP )?PRIVATE KEY"),
    "bearer_header": re.compile(r"(?i)\bauthorization\s*[:=]\s*['\"]?bearer\s+[A-Za-z0-9._\-]{20,}"),
    "url_credentials": re.compile(r"\b[a-z][a-z0-9+.\-]*://[^/\s:@]+:[^/\s:@]{3,}@[^\s/]+"),
    "generic_assignment": re.compile(
        r"(?i)\b(?:api[_-]?key|secret|passwd|password|token)\b\s*[:=]\s*['\"][A-Za-z0-9_\-/+=]{16,}['\"]"
    ),
}

# Files whose content must never be read into a prompt.
SENSITIVE_FILE_GLOBS = [
    ".env", ".env.*", "*.env", "*.pem", "*.key", "*.p12", "*.pfx", "*.jks",
    "id_rsa*", "id_ed25519*", "id_ecdsa*", "credentials*", "*.kdbx", ".netrc",
    "secrets.*", "*.secret", "*.secrets",
]
# Names that are safe templates even though they match the globs.
SAFE_TEMPLATE_SUFFIXES = (".example", ".sample", ".template")


@dataclass(frozen=True)
class Finding:
    kind: str
    line: int
    preview: str  # always redacted


def _redact_match(text: str) -> str:
    return text[:4] + "…[redacted]" if len(text) > 8 else "[redacted]"


def scan_text(text: str) -> list[Finding]:
    findings: list[Finding] = []
    for lineno, line in enumerate(text.splitlines(), start=1):
        for kind, pat in PATTERNS.items():
            m = pat.search(line)
            if m:
                findings.append(Finding(kind, lineno, _redact_match(m.group(0))))
    return findings


def scan_diff_added_lines(diff: str) -> list[Finding]:
    """Scan only lines added by a unified diff."""
    added = [ln[1:] for ln in diff.splitlines() if ln.startswith("+") and not ln.startswith("+++")]
    return scan_text("\n".join(added))


def is_sensitive_filename(path: str) -> bool:
    name = path.replace("\\", "/").rsplit("/", 1)[-1]
    if name.endswith(SAFE_TEMPLATE_SUFFIXES):
        return False
    return any(fnmatch.fnmatch(name, g) for g in SENSITIVE_FILE_GLOBS)


def redact(text: str) -> str:
    """Replace secret-looking substrings; used for logs and error messages."""
    out = text
    for pat in PATTERNS.values():
        out = pat.sub(lambda m: _redact_match(m.group(0)), out)
    return out


def redact_known(text: str, secrets: list[str]) -> str:
    """Also remove exact secret values we know about (tokens from the environment)."""
    for s in secrets:
        if s and len(s) >= 8:
            text = text.replace(s, "[redacted]")
    return redact(text)
