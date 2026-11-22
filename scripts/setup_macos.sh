#!/usr/bin/env bash
# Repo Janitor setup for macOS. Creates .venv, installs pinned dependencies, copies config templates.
set -euo pipefail
cd "$(dirname "$0")/.."
PY="${PYTHON:-python3}"
"$PY" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)' || { echo "Python 3.10+ is required"; exit 1; }
command -v git >/dev/null || { echo "git is required"; exit 1; }
"$PY" -m venv .venv  # on macOS: brew install python git if missing
.venv/bin/python -m pip install --upgrade pip >/dev/null
.venv/bin/python -m pip install -r requirements-dev.txt
[ -f config/settings.yaml ] || cp config/settings.example.yaml config/settings.yaml
[ -f config/repositories.yaml ] || cp config/repositories.example.yaml config/repositories.yaml
[ -f .env ] || { cp .env.example .env; chmod 600 .env; }
echo
echo "Repo Janitor installed. Next steps:"
echo "  1. Edit .env (GEMINI_API_KEY), config/settings.yaml (llm.model) and config/repositories.yaml"
echo "  2. source .venv/bin/activate && python -m app.main --validate-config"
echo "  3. python -m app.main --dry-run"
