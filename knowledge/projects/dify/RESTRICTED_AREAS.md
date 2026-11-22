# Dify - Restricted Areas

> **AUTONOMOUS MODIFICATION DISABLED: custom license requires compliance review.**

Treat everything as read-only until the user completes review. If later enabled, the areas below need explicit user approval.

## License and legal
- `LICENSE`: never edit. Frontend logo/copyright must not be removed or modified (`web/` directory and web Docker image are "the frontend"); multi-tenant use needs written authorization (https://raw.githubusercontent.com/langgenius/dify/main/LICENSE).
- `SECURITY.md`: report vulnerabilities privately via GitHub Security Advisories, never publicly (https://raw.githubusercontent.com/langgenius/dify/main/SECURITY.md).

## Auth and secrets
- No dedicated auth rules file was read. Evidence of sensitivity: web owners for "auth, account" and `service/base.ts` in CODEOWNERS (https://raw.githubusercontent.com/langgenius/dify/main/.github/CODEOWNERS); backend rule to rebuild trusted internal references from validated database state after payload/async boundaries, and outbound HTTP only via `core.helper.ssrf_proxy` (https://raw.githubusercontent.com/langgenius/dify/main/api/AGENTS.md); `api/.importlinter` has a `no-direct-rsa-imports` contract (see ARCHITECTURE.md).
- `.env`, `api/.env`, `web/.env.local`, `docker/.env`, `docker/middleware.env`: local secrets/config; `./dev/setup` overwrites them (https://raw.githubusercontent.com/langgenius/dify/main/api/README.md). Do not read values into outputs or commit them. `SECRET_KEY` lives in `api/.env` (same URL).

## Database migrations
- `api/migrations` (Alembic) has dedicated CODEOWNERS (snakevash, laipz8200, MRZHUH) (CODEOWNERS). `./dev/start-api` and `make prepare-api` run migrations (api/README.md, Makefile). `db-migration-test.yml` exists (name only). Do not create or edit migrations autonomously.
- api/AGENTS.md sets no explicit migration rule (https://raw.githubusercontent.com/langgenius/dify/main/api/AGENTS.md); new models must inherit `TypeBase`.

## CI and GitHub config
- `.github/` (workflows, CODEOWNERS, dependabot, templates, actions): CODEOWNERS lists `/.github/CODEOWNERS` for laipz8200 and crazywoola (CODEOWNERS). Contains `deploy-*.yml` workflows (names only: https://api.github.com/repos/langgenius/dify/contents/.github/workflows).

## Docker and deployment
- `docker/` owned by laipz8200 (CODEOWNERS). Keep `docker/.env.example` to default-start variables; optional settings go in `docker/envs/*.env.example`; `docker/.env` overrides service env files (https://raw.githubusercontent.com/langgenius/dify/main/AGENTS.md).
- Dockerfiles, `docker-compose*.yaml`, Makefile build/push targets: no builds or pushes (https://raw.githubusercontent.com/langgenius/dify/main/Makefile). `make dev-clean` deletes volume dirs and `api/storage` (Makefile).

## Public API contracts and generated files
- Generated OpenAPI/TS contracts (`packages/contracts`, `api/openapi/markdown`): regenerate via the documented generator, never hand-edit (https://raw.githubusercontent.com/langgenius/dify/main/api/README.md; https://raw.githubusercontent.com/langgenius/dify/main/web/AGENTS.md). `/packages/contracts/` owned by crazywoola, laipz8200 (CODEOWNERS).
- Do not add generated React icons under `web/app/components/base/icons/src/` (web/AGENTS.md).
- Response contract lint (`api/dev/lint_response_contracts.py`) guards API responses (style.yml).

## Lockfiles
- `pnpm-lock.yaml` (root) and uv lock (`uv lock --project api --check` runs in CI: https://raw.githubusercontent.com/langgenius/dify/main/.github/workflows/api-tests.yml). Do not change lockfiles unless the task is a dependency bump; `dependabot.yml` exists (name only).

## Project-specific
- `web/AGENTS.md`: do not remove the `nextjs-agent-rules` block from AGENTS.md; do not run local API and proxy on port 5001 simultaneously; do not add handwritten REST helpers or DTO mirrors (https://raw.githubusercontent.com/langgenius/dify/main/web/AGENTS.md).
- Backend billing client generated check (`generate_billing_client.py --check`) and enterprise/billing code have owners (style.yml, CODEOWNERS).
- Plugins, RAG, triggers, async workflow have named domain owners (CODEOWNERS).
- `.agents/skills`, `/oxlint-suppressions.json` have owners (CODEOWNERS).
- Do not start long-running services in routine agent work (api/AGENTS.md).

## UNVERIFIED
- Whether `api/migrations` has extra local rules; `.github/instructions/` contents; dependabot settings; any secrets-handling policy beyond the above.
