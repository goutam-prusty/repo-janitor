# Dify - Testing Guide

> **AUTONOMOUS MODIFICATION DISABLED: custom license requires compliance review.** Commands here are documentation only until review is complete.

## Backend (api/)
- Layout of `api/tests`: `unit_tests`, `e2e_tests`, `fixtures`, `helpers`, `conftest.py`, `pytest_dify.py`, `pytest_timing.py`, `tool_fixtures.py`, `workflow_test_utils.py` (https://api.github.com/repos/langgenius/dify/contents/api/tests). CI also references `api/tests/integration_tests` and `api/tests/test_containers_integration_tests`, and provider tests under `api/providers/vdb/*/tests/unit_tests` and `api/providers/trace/*/tests/unit_tests` (https://raw.githubusercontent.com/langgenius/dify/main/.github/workflows/api-tests.yml).
- Local unit run: `make test` from repo root; targeted: `make test TARGET_TESTS=./api/tests/unit_tests/<path>` (https://raw.githubusercontent.com/langgenius/dify/main/api/README.md and https://raw.githubusercontent.com/langgenius/dify/main/AGENTS.md in api/AGENTS.md).
- `make test` uses pytest `-n auto`, benchmark plugin disabled, timeout `PYTEST_TIMEOUT` default 20s; covers unit, e2e contract tests, VDB/trace provider unit tests, then controller tests separately (https://raw.githubusercontent.com/langgenius/dify/main/Makefile).
- Integration tests: run only in CI, not required locally (https://raw.githubusercontent.com/langgenius/dify/main/AGENTS.md; api/README.md). CI shards them 1-4, uses `--start-middleware`, timeout 180s (api-tests.yml). `make test-all` needs middleware/Docker (Makefile).
- Setup: `uv sync --project api --group dev` (api/README.md). Pytest defaults live in `api/pyproject.toml` `tool.pytest_env` (api/README.md).
- Test-layout and naming requirements: follow the backend developer guide (api/AGENTS.md at https://raw.githubusercontent.com/langgenius/dify/main/api/AGENTS.md); guide not read.
- CI guards forbid new spec mocks, session mocks, and test doubles (style.yml: https://raw.githubusercontent.com/langgenius/dify/main/.github/workflows/style.yml). Issue #45585 ("too much Mock(spec=") relates (https://github.com/langgenius/dify/issues/45585).
- Coverage uploaded to Codecov flag `api` in CI (api-tests.yml).

## Lint / type checks (backend)
- `make lint` (ruff format, ruff check --fix, contract lint, guard scripts, lint-imports, dotenv-linter) - modifies files (Makefile).
- `make check` (ruff check, no fix) and `make type-check` (pyrefly via `./dev/pyrefly-check-local`) (Makefile). `make type-check-core` is what CI runs (style.yml).

## Frontend (web/)
Policy source: https://raw.githubusercontent.com/langgenius/dify/main/web/docs/test.md
- Run from `web/`, always pass `--project unit` or `--project browser`:
  - `vp test run --project unit path/to/spec`
  - `vp test run --project browser path/to/spec.browser.spec.tsx`
  - `vp test run --project unit --changed=origin/main`
- package.json scripts: `test` = `vp test --project unit`; `test:browser` = `vp test --project browser`; `type-check` = `tsrs --runExternalCode --noEmit`; `lint:tss` = `tsslint --project tsconfig.json` (https://raw.githubusercontent.com/langgenius/dify/main/web/package.json).
- Naming: browser specs `*.browser.spec.{ts,tsx}` under `{app,features}/**`; new component specs in sibling `__tests__/`; cross-feature in `web/__tests__/`; presets `web/test/`; mocks `web/__mocks__/`.
- Policy: test observable behavior; mock only real boundaries with a `// boundary: <reason>` comment; prefer role/label queries; no fixed sleeps or real network; `it.fails` with issue link for known bugs; coverage is diagnostic, no target percentage.
- Browser Mode uses Chromium (test.md), so it needs a browser install - UNVERIFIED how it is installed.
- Root-level checks CI runs: `vp run -w check`, `vp run -r type-check`, `vp run @dify/tooling#test run` (style.yml).

## CI overview
- `api-tests.yml`: api-unit (Python 3.12 in workflow), api-integration (4 shards), api-coverage. `uv lock --project api --check` runs first. Note pyproject requires Python ~=3.13 (see TECH_STACK.md) while the fetched workflow shows 3.12 for tests; style.yml uses 3.13.
- E2E: `web-e2e.yml` and `e2e/` exist (names only).

## UNVERIFIED
- Contents of `web-tests.yml`, `packages/tooling/README.md`, backend developer guide, `e2e/` instructions.
- Whether `make test` works without any running services (CI unit job has no service containers, per api-tests.yml, which suggests yes).
- Real runtime or pass rate of any suite; none were executed.
