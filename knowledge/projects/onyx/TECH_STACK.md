# Onyx - Tech Stack

Source for all Python facts: https://raw.githubusercontent.com/onyx-dot-app/onyx/main/pyproject.toml (versions as read; may drift).

## Backend
- Python >=3.13 required (3.14 not yet supported per https://raw.githubusercontent.com/onyx-dot-app/onyx/main/CONTRIBUTING.md).
- uv manages deps (`package = false`), default groups `backend`, `dev`, `ee`, `model_server`; workspace member `tools/ods`.
- FastAPI 0.133.1, Starlette 1.3.1, uvicorn 0.49.0, pydantic 2.12.5, fastapi-users 15.0.4.
- SQLAlchemy 2.0.50, alembic 1.18.4, asyncpg, psycopg2-binary, celery 5.5.1, redis 5.0.8, opensearch-py 3.2.0.
- LLM: litellm 1.100.4, openai, google-genai, cohere, voyageai, langchain-core 1.3.3.
- Model server group: torch 2.9.1, transformers, sentence-transformers.
- `ee` dependency group: posthog 3.7.4.
- Connector SDKs: google-api-python-client, jira, PyGithub, python-gitlab, slack-sdk, boxsdk, hubspot-api-client.
- Pinned with warnings: markitdown 0.1.7 (review `get_markitdown_converter` before bump), openpyxl 3.0.10.

## Backend tooling
- Ruff 0.16.1: line length 88, py313; families ARG ASYNC B C4 C901 E F FURB G004 I LOG PERF PIE S TID W; mccabe max 20; per-file ignores for alembic, tests, scripts, documentation.
- Type check: `ty` 0.0.63 (root `./backend`). basedpyright present but `typeCheckingMode = "off"`.
- Tests: pytest 9.0.3, pytest-asyncio, pytest-xdist, pytest-repeat, pytest-alembic, hypothesis, faker.
- Hooks: pre-commit 4.6.2 group, but AGENTS.md says hooks run with `prek` (installed by `uv sync`). Source: https://raw.githubusercontent.com/onyx-dot-app/onyx/main/AGENTS.md
- Also zizmor 1.25.2 (workflow audit), onyx-devtools `ods` 0.13.16.

## Frontend (https://raw.githubusercontent.com/onyx-dot-app/onyx/main/web/package.json)
- Next.js 16.3.3, React 19.2.8, Tailwind ^4.3.3, SWR, zustand, next-intl ^4.13.7, Sentry, motion.
- Lint/format: oxlint ^1.66.0, oxfmt 0.59.0. TypeScript ^5.9.3 plus `typescript-7` alias used by `types:check`.
- Tests: Jest ^30.4.2 + React Testing Library; Playwright for e2e; Storybook 10.5.0.
- Package manager: bun (CI pins bun 1.3.13 in https://raw.githubusercontent.com/onyx-dot-app/onyx/main/.github/workflows/pr-jest-tests.yml); no `packageManager` field.
- Design system "Opal" in `web/lib/opal` (https://raw.githubusercontent.com/onyx-dot-app/onyx/main/web/AGENTS.md).

## Infra
- Docker Compose (`deployment/docker_compose`), Helm, Terraform provider, Go tests workflow. Source: workflow list at https://api.github.com/repos/onyx-dot-app/onyx/contents/.github/workflows (e.g. pr-golang-tests.yml, pr-helm-chart-testing.yml).

## UNVERIFIED
- `mobile/` (React Native/Expo per AGENTS.md) and `desktop/` (Tauri) dependency details.
- pytest markers beyond backend/pytest.ini: that file lists `slow`, `alembic`, `nightly`, `craft_skill_isolation` (https://raw.githubusercontent.com/onyx-dot-app/onyx/main/backend/pytest.ini).
