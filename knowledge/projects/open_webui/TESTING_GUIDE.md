# Open WebUI - Testing Guide

## What upstream says
- Contributors must run relevant existing checks and report failures; never remove, disable or weaken tests. New or rewritten automated tests need an explicit maintainer request (https://docs.openwebui.com/contributing/).
- Provide reproducible evidence from the running app: setup, steps, expected vs observed (same URL).
- The development page lists no test command; its checks are `npm run build` and loading the app, plus `/docs` when `ENV=dev` (https://docs.openwebui.com/getting-started/advanced-topics/development).

## Frontend
- Unit tests: `npm run test:frontend` = `vitest --passWithNoTests` (https://raw.githubusercontent.com/open-webui/open-webui/main/package.json). CI job "Unit Tests" runs `npm ci --force` then this, timeout 10 min, Node 22 (https://raw.githubusercontent.com/open-webui/open-webui/main/.github/workflows/frontend.yaml).
- `--passWithNoTests` means an empty suite passes; existence of any test files was NOT verified.
- E2E: `cy:open` = `cypress open` (interactive, needs a running app) (package.json URL). Cypress directory contents not read.
- Type/lint: `npm run check` (svelte-check), `npm run lint:frontend` (`eslint . --fix`, modifies files) (package.json URL).
- Format + i18n gate in CI: `npm run format`, `npm run i18n:parse`, then `git diff --exit-code` must be clean; then `npm run build` with `NODE_OPTIONS=--max-old-space-size=8192` (frontend.yaml URL).

## Backend
- CI "Python CI" (paths `backend/**`, pyproject.toml, uv.lock) has two jobs, neither runs pytest (https://raw.githubusercontent.com/open-webui/open-webui/main/.github/workflows/backend.yaml):
  - format-check on Python 3.11 and 3.12: `ruff format --check . --exclude .venv --exclude venv` and `ruff check --select=F --ignore=F401,F403,F405,F541,F811,F841 --output-format=github .`
  - lock-check: `backend/update-locks.sh` then `test -z "$(git status --porcelain -- backend)"`
- pyproject has `pytest-asyncio>=1.0.0` as a dev dependency and no `[tool.pytest]` section (https://raw.githubusercontent.com/open-webui/open-webui/main/pyproject.toml). No documented pytest command was found.
- Pre-commit: ruff (with fixes) and ruff-format on `backend`, ruff v0.15.5 (https://raw.githubusercontent.com/open-webui/open-webui/main/.pre-commit-config.yaml).
- `lint:backend` runs `pylint backend/`; whether pylint is a declared dependency is unknown.

## Manual verification
- Frontend http://localhost:5173, backend http://localhost:8080; backend needs `WEBUI_SECRET_KEY` set (development page URL).
- Test fixtures dir exists: `test/test_files/image_gen` (https://github.com/open-webui/open-webui).

## Recommended order for a prepared patch (derived from sources above)
1. Frontend change: `npm run format`, `npm run i18n:parse`, confirm `git diff` shows only intended files, `npm run check`, `npm run test:frontend`.
2. Backend change: `ruff format --check`, the `ruff check --select=F ...` line above.
3. Report results honestly, including failures.

## UNVERIFIED
- `regression.yaml` content (fetch failed twice; what it runs is unknown).
- Any pytest tests under `backend/open_webui/test` (listing blocked/failed).
- Existence and contents of vitest unit tests and `cypress/` specs.
- Whether `npm run test:frontend` passes on a clean checkout.
