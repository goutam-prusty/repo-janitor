# Onyx - Commands

Strict allowlist. Nothing outside the ALLOWED table may be run. "Repo root" means the repository root.

## ALLOWED by default
| Command | Purpose | Working dir | Cost | Modifies files | External services | Source |
|---|---|---|---|---|---|---|
| `uv sync --frozen` | create .venv with pinned deps | repo root | medium (downloads) | yes (.venv only) | package index | https://raw.githubusercontent.com/onyx-dot-app/onyx/main/AGENTS.md |
| `uv run pytest -xv backend/tests/unit` | backend unit tests | repo root | low-medium | no | none | https://raw.githubusercontent.com/onyx-dot-app/onyx/main/backend/AGENTS.md |
| `uv run ty check` | backend static type check | repo root | medium | no | none | https://raw.githubusercontent.com/onyx-dot-app/onyx/main/CONTRIBUTING.md |
| `prek run --files <path> [<path> ...]` | run hooks on touched files | repo root | low | yes (formatters may rewrite) | none | https://raw.githubusercontent.com/onyx-dot-app/onyx/main/AGENTS.md |
| `python3 backend/lint/check_import_boundaries.py` | import boundary lint | repo root | low | no | none | https://raw.githubusercontent.com/onyx-dot-app/onyx/main/backend/AGENTS.md |
| `bun install --frozen-lockfile` | install web deps | `web/` | medium | yes (node_modules) | package registry | https://raw.githubusercontent.com/onyx-dot-app/onyx/main/.github/workflows/pr-jest-tests.yml |
| `bun run test` | Jest tests | `web/` | low-medium | no | none | web/package.json: https://raw.githubusercontent.com/onyx-dot-app/onyx/main/web/package.json |
| `bun run lint` (oxlint) | frontend lint | `web/` | low | no | none | web/package.json |
| `bun run format:check` | check formatting | `web/` | low | no | none | web/package.json |
| `python3 scripts/format_docs.py --write` | format docs | `documentation/` | low | yes | none | https://raw.githubusercontent.com/onyx-dot-app/onyx/main/documentation/AGENTS.md |

Notes: Only apply write-modes to files inside VERIFIED_COMMUNITY_PATH_GLOBS; `prek run --files` must list only such files. `bun run lint:fix` / `oxfmt` modify files, run them only on permitted paths.
`uv run ty check` working directory: CONTRIBUTING.md gives it without a directory; CI runs it from repo root (pr-python-checks.yml). `prek` full-repo runs (`prek run --all-files`) are not allowed because they may rewrite restricted files.

## NOT ALLOWED by default (need services, secrets, or are expensive or destructive)
| Command | Why | Source |
|---|---|---|
| `uv run --env-file .vscode/.env pytest backend/tests/external_dependency_unit` | needs Postgres, Redis, MinIO, OpenSearch, secrets | backend/AGENTS.md |
| `uv run --env-file .vscode/.env pytest backend/tests/integration` | needs full live deployment | backend/AGENTS.md |
| `cd web && bun run playwright <TEST_NAME>` | needs full stack | web/AGENTS.md |
| `docker compose ... up -d` (dev/full) | starts containers | CONTRIBUTING.md |
| `uv run alembic upgrade head`, `alembic revision` | DB / restricted migrations | backend/AGENTS.md |
| `uvicorn ...`, `bun run dev`, `python ./scripts/dev_run_background_jobs.py` | long-running servers | CONTRIBUTING.md |
| `uv run playwright install`, `bun run build` | heavy downloads / builds | CONTRIBUTING.md, package.json |
| `prek install`, `prek run --all-files` | installs git hooks / touches whole repo | AGENTS.md |
| `ods ...` (type-coverage, check-getattr), `python3 tools/i18n/check_copy_changes.py` | tooling not verified runnable offline | web/AGENTS.md, backend/AGENTS.md |
| psql / `docker exec ... psql` | live DB | AGENTS.md |
| `git rebase`, `git fetch` (branch hygiene) | operate only if coordinator permits | AGENTS.md |

## UNVERIFIED
- Whether `bun run test` needs extra setup locally (CI used `bun run test -- --ci ...`).
- Exact `types:check` invocation outside the package script (script defined in web/package.json; it uses `next typegen`, left out of the allowlist).

## Verified against a real clone (2026-11-22, `main` @ 2582a29)
`backend/lint/check_import_boundaries.py` exists. `documentation/developers/api_reference/openapi.json` (listed as restricted elsewhere) does not exist in this checkout; the restriction is harmless but stale. `uv run pytest -x backend/tests/unit` was **not executed** (dependency install and runtime not tried).
