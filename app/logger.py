"""Rotating text log plus an append-only JSONL run history. Secrets are redacted."""
from __future__ import annotations

import json
import logging
import os
from datetime import datetime, timezone
from logging.handlers import RotatingFileHandler
from pathlib import Path

from .secret_scanner import redact_known


def _known_secrets() -> list[str]:
    vals = []
    for k, v in os.environ.items():
        if v and any(t in k.upper() for t in ("TOKEN", "KEY", "SECRET", "PASSWORD")):
            vals.append(v)
    return vals


class RedactingFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        return redact_known(super().format(record), _known_secrets())


def setup_logging(log_dir: Path, level: str = "INFO", console: bool = True) -> logging.Logger:
    log_dir.mkdir(parents=True, exist_ok=True)
    logger = logging.getLogger("repo_janitor")
    logger.handlers.clear()
    logger.setLevel(getattr(logging, level.upper(), logging.INFO))
    fmt = RedactingFormatter("%(asctime)s %(levelname)s %(message)s")
    fh = RotatingFileHandler(log_dir / "repo_janitor.log", maxBytes=1_000_000, backupCount=5, encoding="utf-8")
    fh.setFormatter(fmt)
    logger.addHandler(fh)
    if console:
        sh = logging.StreamHandler()
        sh.setFormatter(fmt)
        logger.addHandler(sh)
    logger.propagate = False
    return logger


def get_logger() -> logging.Logger:
    return logging.getLogger("repo_janitor")


class RunHistory:
    """One JSON object per line; each run appends exactly one record."""

    def __init__(self, log_dir: Path):
        self.path = Path(log_dir) / "runs.jsonl"

    def append(self, record: dict) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        record = {"timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds"), **record}
        line = redact_known(json.dumps(record, default=str, ensure_ascii=False), _known_secrets())
        with open(self.path, "a", encoding="utf-8") as fh:
            fh.write(line + "\n")

    def recent(self, n: int = 20) -> list[dict]:
        if not self.path.exists():
            return []
        rows = []
        for line in self.path.read_text(encoding="utf-8").splitlines()[-n:]:
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError:
                continue
        return rows
