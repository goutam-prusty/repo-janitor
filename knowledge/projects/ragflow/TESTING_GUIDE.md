# RAGFlow - Testing Guide

## Go tiers (https://raw.githubusercontent.com/infiniflow/ragflow/main/AGENTS.md)
| Tier | Tag | Default | Needs |
|---|---|---|---|
| Unit | none | yes | no external services (in-memory SQLite, miniredis, httptest) |
| Integration | `integration` | no | MySQL, MinIO, ES, Infinity, LLM |
| E2E | `e2e` | no | full ingest-to-retrieve with real services |
| Manual | `manual` | no | slow DeepDoc tests, local only, never CI |
| Native | `cgo` / `!cgo` | with CGO | native static libs |
- Unit tests must not depend on external services; real-service tests must carry the matching tag.
- Prefer package-scoped runs: `bash build.sh --test ./internal/<pkg>/...`.
- Unit tests still need the C++ static lib in CI (`build.sh --cpp` first) and CI excludes `internal/storage` and `internal/handler` from the unit run (https://raw.githubusercontent.com/infiniflow/ragflow/main/.github/workflows/sep-tests.yml). Whether a given package builds without native libs locally is UNVERIFIED; try and report.
- After a Go build, run each changed server mode's help command (AGENTS.md).

## Python unit tests (root)
- `run_tests.py` wraps `python -m pytest` on `test/unit_test` with options `-c` coverage, `-p` parallel (xdist), `-i`, `-v`, `-t FILE`, `-k EXPR`, `-m MARKERS`, `-d N`; no external services (https://raw.githubusercontent.com/infiniflow/ragflow/main/run_tests.py). The directory `test/unit_test` was not listed in the repo `test/` listing (dirs: api, benchmark, fixtures, integration, playwright, testcases), so it may not exist; UNVERIFIED (https://api.github.com/repos/infiniflow/ragflow/contents/test).
- pytest config in root `pyproject.toml`: `testpaths=["test"]`, strict markers p0-p3/smoke/auth/asyncio, warnings are errors (except DeprecationWarning) (https://raw.githubusercontent.com/infiniflow/ragflow/main/pyproject.toml).
- Standalone tests at `test/test_check_files.py` and `test/test_cajal_template_unit.py` exist (file listing); contents unread.

## API/SDK suites (service-dependent)
- `test/testcases/test_sdk_api` and `test/testcases/test_http_api` require a running RAGFlow stack (Docker, ES or Infinity, TEI model), `HOST_ADDRESS`, `HTTP_API_TEST_LEVEL` (p1/p2/p3) (https://raw.githubusercontent.com/infiniflow/ragflow/main/test/README.md).
- `sdk/python/test/` has `conftest.py`, `test_frontend_api`, `test_http_api`; `sdk/python/tests/test_session.py` (https://api.github.com/repos/infiniflow/ragflow/contents/sdk/python/test). Contents unread; they likely need a live server (UNVERIFIED).
- `test/testcases` holds `configs.py`, `conftest.py`, `libs`, `test_sdk_api`, `utils` (contents API listing).

## Frontend
- Jest (`npm run test` = `jest --no-cache --coverage`), `npm run lint` (oxlint src), `npm run format:check`, `npm run type-check` (tsc --noEmit) (https://raw.githubusercontent.com/infiniflow/ragflow/main/web/package.json). Tests go in `__tests__/` (web/AGENTS.md). jsdom cannot verify layout.

## CI summary (sep-tests.yml)
Preflight (lefthook check-only + web checks) -> Go unit tests -> Infinity and Elasticsearch stack tests (Go API tests, `pytest test/testcases/test_sdk_api --level=p2`) -> native backend tests -> Go integration. Runs only for non-draft PRs with label `ci`, on pushes to main/version branches, and daily at 16:00 UTC. Last ~20k chars of the file were not read.

## Guidance for the agent
- Default to: lint/format of touched files + narrowest unit test.
- Do not start docker stacks. If a change needs them, stop and hand off to a human.
- When adding a test, mirror the neighbor tests' naming and tier rules.
