# Dify - Commands Allowlist

> **AUTONOMOUS MODIFICATION DISABLED: custom license requires compliance review.** No command here may be run until the user completes review and enables it. Commands were read from docs, not executed.

Anything not in the table is not allowed. "Default" = allowed by default once review is complete.

Sources: M = https://raw.githubusercontent.com/langgenius/dify/main/Makefile ; A = https://raw.githubusercontent.com/langgenius/dify/main/api/README.md ; AA = https://raw.githubusercontent.com/langgenius/dify/main/api/AGENTS.md ; W = https://raw.githubusercontent.com/langgenius/dify/main/web/package.json ; T = https://raw.githubusercontent.com/langgenius/dify/main/web/docs/test.md ; S = https://raw.githubusercontent.com/langgenius/dify/main/.github/workflows/style.yml ; R = https://raw.githubusercontent.com/langgenius/dify/main/package.json

| Command | Purpose | Working dir | Cost | Modifies files | External services | Default | Source |
|---|---|---|---|---|---|---|---|
| `make test TARGET_TESTS=./api/tests/unit_tests/<path>` | targeted backend unit tests | repo root | low | no (caches only) | no | allowed | AA |
| `make test` | backend unit suite (xdist) | repo root | high | no (caches/coverage) | no | not allowed (full suite) | M, A |
| `make check` | ruff check, no fix, on `./api` | repo root | low | no | no | allowed | M |
| `make type-check` | pyrefly via `./dev/pyrefly-check-local` | repo root | medium | no | no | allowed | M, AA |
| `make type-check-core` | same type check as CI | repo root | medium | no | no | allowed | M, S |
| `uv run --directory api --dev lint-imports` | import-linter contracts | repo root | medium | no | no | allowed | S |
| `uv run --project api --dev python api/dev/lint_response_contracts.py --fail-on-mismatch` | API response contract lint | repo root | low | no | no | allowed | S |
| `uv run --project api dotenv-linter ./api/.env.example ./web/.env.example` | env example lint | repo root | low | no | no | allowed | S |
| `make lint` | format + `ruff check --fix` + guards + lint-imports + dotenv | repo root | medium | yes (rewrites code) | no | allowed only on files in the approved task; review diff | M, AA |
| `make format` | `ruff format` on `./api` | repo root | low | yes | no | allowed on approved scope | M |
| `uv sync --project api --group dev` | install backend dev deps | repo root | medium | yes (venv) | network | not allowed without approval | A |
| `vp test run --project unit path/to/spec` | targeted frontend unit test | `web/` | low | no | no | allowed (needs deps installed) | T |
| `vp test run --project unit --changed=origin/main` | frontend tests affected by branch | `web/` | medium | no | no | allowed | T |
| `pnpm -C web type-check` (script `tsrs --runExternalCode --noEmit`) | frontend type check | repo root | medium | no | no | allowed | W |
| `pnpm lint:tss` in `web/` (`tsslint --project tsconfig.json`) | frontend tsslint | `web/` | medium | no | no | allowed | W, S |
| `vp run lint:browser-spec-policy` | browser spec policy check | `web/` | low | no | no | allowed | S |
| `vp test run --project browser path/to/spec.browser.spec.tsx` | Browser Mode (Chromium) test | `web/` | high | no | browser runtime | not allowed by default | T |
| `vp test run --project unit` (no path) | full frontend unit project | `web/` | high | no | no | not allowed (full suite) | T |
| `make test-all` | unit + integration + VDB smoke (middleware) | repo root | high | yes | Docker, DB services | NOT ALLOWED | M |
| `make dev-setup` / `make prepare-docker` / `./dev/setup` | env copy, install, start middleware, migrate | repo root | high | yes (overwrites `.env`) | Docker, DB | NOT ALLOWED | M, A |
| `make dev-clean` | stops middleware and deletes volumes and `api/storage` | repo root | medium | yes, destructive | Docker | NOT ALLOWED | M |
| `make build-*`, `make push-*`, `make build-push-*` | Docker image build/push | repo root | high | yes | Docker, registry | NOT ALLOWED | M |
| `./dev/start-api`, `start-web`, `start-worker`, `start-beat`, `start-docker-compose` | run services (api runs migrations) | repo root | high | yes | DB, Redis, Docker | NOT ALLOWED (no long-running services) | A, AA |
| `docker compose up -d` in `docker/` | deploy stack | `docker/` | high | yes | Docker | NOT ALLOWED | https://raw.githubusercontent.com/langgenius/dify/main/docs/ADVANCED_SETUP.md |
| `flask db upgrade` (within `prepare-api`) | run migrations | `api/` | medium | yes (DB) | DB | NOT ALLOWED | M |
| `pnpm -C packages/contracts gen-api-contract` | regenerate API contracts | repo root | medium | yes (generated) | no | not allowed by default (restricted area) | A |
| `pnpm build`-type scripts (`next build`, `vp build`) | frontend build | `web/` | high | yes | no | NOT ALLOWED | W |
| `pnpm dev`, `pnpm -C web dev`, `storybook` | dev servers | root / `web/` | high | no | API/proxy | NOT ALLOWED | R, W |
| `pnpm install` (in `prepare-web`) | install deps | repo root | medium | yes | network | not allowed without approval | M |

Other root scripts seen but unclassified: `check` = `vp run check:cached`, `knip`, `lint:eslint`, `lint:oxlint` (R, W). Treat as medium cost, not allowed by default until approved.

## Notes
- Backend commands run via `uv run --project api <command>` (https://raw.githubusercontent.com/langgenius/dify/main/AGENTS.md).
- Integration tests are CI-only and not a local requirement (AGENTS.md; A).
- `./dev/reformat` runs lint-imports, `ruff check --fix`, `ruff format`, dotenv-linter and pyrefly (https://raw.githubusercontent.com/langgenius/dify/main/dev/reformat); it modifies files.

## UNVERIFIED
- Whether `pnpm -C web type-check` is the intended invocation (CI uses `vp run -r type-check`, S).
- Actual runtime/cost of any command (estimates are from scope, not measured).
- `pyrefly-check-local` script contents (fetch failed).
- Exact meaning of root `check:cached`.
