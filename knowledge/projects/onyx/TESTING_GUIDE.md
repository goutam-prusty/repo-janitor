# Onyx - Testing Guide

Sources: https://raw.githubusercontent.com/onyx-dot-app/onyx/main/backend/tests/README.md , https://raw.githubusercontent.com/onyx-dot-app/onyx/main/backend/AGENTS.md , https://raw.githubusercontent.com/onyx-dot-app/onyx/main/AGENTS.md , https://raw.githubusercontent.com/onyx-dot-app/onyx/main/web/AGENTS.md

## Test types
| Type | Location | Needs | Notes |
|---|---|---|---|
| Unit | `backend/tests/unit` | nothing external | mock I/O with unittest.mock; for isolated logic |
| External dependency unit | `backend/tests/external_dependency_unit` | real Postgres, Redis, MinIO, OpenSearch, maybe LLM key | Onyx processes not running |
| Integration | `backend/tests/integration` | full live deployment | no mocking of Onyx code; prefer this type |
| Playwright e2e | `web/tests/e2e` | full stack | use `bun run playwright`, not bunx/npx |
| Jest | `web` | none | React Testing Library; see `web/tests/README.md` (not read) |
Only unit and Jest tests are runnable without services.

## Rules
- Prefer integration tests. A regression test must be shown to fail with the fix reverted.
- No sleeps, skips, or retries to hide flakiness; stop and ask a human after three failed fix rounds.
- Tests must not leave state behind (rows, Redis keys, global defaults). Use the `enable_ee` fixture rather than `global_version.set_ee()` (tests README).
- Use pytest-repeat to hunt flakiness (`--count=N`), only for unit-level targets.
- `backend/pytest.ini`: markers `slow`, `alembic`, `nightly`, `craft_skill_isolation`; `addopts = --tb=short`; `pythonpath = .` (https://raw.githubusercontent.com/onyx-dot-app/onyx/main/backend/pytest.ini).
- Real-LLM tests use cheap tier models named in backend/AGENTS.md.
- Secrets for tests resolve from env, `.vscode/.env`, then AWS Secrets Manager; do not skip tests when missing, ask the user (AGENTS.md).
- Frontend: one test file per source file; type-coverage floors in `web/.type-coverage-baseline.yaml`; oxlint enforces timing rules in tests.

## CI reference
- Unit CI command: `py.test -o junit_family=xunit2 -v -n auto backend/tests/unit` with `PYTHONPATH=./backend`, `DISABLE_TELEMETRY=true` (https://raw.githubusercontent.com/onyx-dot-app/onyx/main/.github/workflows/pr-python-tests.yml).
- Jest CI: `bun install --frozen-lockfile` then `bun run test -- --ci --coverage --maxWorkers=50%` in `web` (https://raw.githubusercontent.com/onyx-dot-app/onyx/main/.github/workflows/pr-jest-tests.yml).
- Type check CI: `ty check --output-format github` (https://raw.githubusercontent.com/onyx-dot-app/onyx/main/.github/workflows/pr-python-checks.yml).
- Connector tests live in `backend/tests/daily/connectors` and need real source credentials (connectors README); not runnable by the agent.

## UNVERIFIED
- Whether the unit suite passes locally without extra env in a fresh sandbox (only CI usage read).
- `web/tests/README.md` and `web/tests/e2e/README.md` (referenced, not read).
