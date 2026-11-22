# Dify - Tech Stack

## Backend (api/)
- Python `~=3.13.0`; uv-managed, `package = false`; pyrefly targets 3.13.0 (https://raw.githubusercontent.com/langgenius/dify/main/api/pyproject.toml).
- Flask 3.x with flask-restx, flask-cors, flask-login, flask-migrate; Celery 5.6.x; redis; gunicorn, gevent; pydantic-settings; psycopg2-binary; OpenTelemetry; sentry-sdk; boto3 and other cloud SDKs (pyproject, same URL).
- uv workspace members: `providers/vdb/*` and `providers/trace/*` (pyproject).
- Dev tools: ruff (>=0.17.3), pyrefly, import-linter, dotenv-linter, pytest (>=9.2.0) with pytest-xdist, pytest-cov, pytest-timeout, pytest-mock, pytest-env, pytest-benchmark, hypothesis, faker, testcontainers (pyproject).
- No `[tool.ruff]` section in pyproject; ruff config is in `api/.ruff.toml` (file exists per https://api.github.com/repos/langgenius/dify/contents/api; contents not read).
- Alembic migrations in `api/migrations` (https://api.github.com/repos/langgenius/dify/contents/api/migrations).
- Middleware: PostgreSQL, Redis, Weaviate (https://raw.githubusercontent.com/langgenius/dify/main/api/README.md).

## Frontend (web/ and root workspace)
- pnpm `12.16.1`, Node `^24.22.1` (https://raw.githubusercontent.com/langgenius/dify/main/package.json).
- Next.js, React, zod, zustand, TanStack Query, oRPC client, i18next, reactflow, lexical, Sentry; versions come from a pnpm catalog (not read) (https://raw.githubusercontent.com/langgenius/dify/main/web/package.json).
- Tooling: vite-plus (`vp`), vite, vinext, vitest + Playwright browser mode, happy-dom, storybook, Testing Library, eslint, oxlint, knip, tsslint, `tsrs` type check, tailwindcss (web/package.json and root package.json).
- Package `dify-web` version 1.20.0 (web/package.json).

## Deployment
- Docker Compose from `docker/`; env in `docker/.env` from `docker/.env.example`, optional settings in `docker/envs/` (https://raw.githubusercontent.com/langgenius/dify/main/docs/ADVANCED_SETUP.md).
- Image builds via Makefile for web, api, sandbox runtime (Makefile).
- Cloudflare build/deploy scripts exist in web/package.json.

## CI (workflow file names only; contents not read)
41 workflows incl. `main-ci.yml`, `api-tests.yml`, `web-tests.yml`, `style.yml`, `db-migration-test.yml`, `pyrefly-diff.yml`, `web-e2e.yml`, `vdb-tests.yml`, `semantic-pull-request.yml`, `deploy-*.yml` (https://api.github.com/repos/langgenius/dify/contents/.github/workflows).

## UNVERIFIED
- Exact dependency versions for the frontend catalog.
- Contents of `.ruff.toml`, workflows, Dockerfiles, `pnpm-workspace.yaml`.
- Whether a Python 3.14 bump is planned beyond open issue https://github.com/langgenius/dify/issues/43768.
