# Onyx - Architecture

## Services
- Four processes for local dev: web (Next.js), API server (FastAPI `onyx.main:app`, port 8080), model server (`model_server.main:app`, port 9000), background jobs (Celery). Source: https://raw.githubusercontent.com/onyx-dot-app/onyx/main/CONTRIBUTING.md
- Data stores: PostgreSQL, Redis (cache), OpenSearch (keyword + vector index), MinIO/S3 object store. Sources: https://raw.githubusercontent.com/onyx-dot-app/onyx/main/AGENTS.md , CONTRIBUTING.md (compose services `index relational_db cache object-store`).
- OpenSearch is the only document index; Vespa is not used, though legacy names such as `vespa_metadata_sync` remain. Source: https://raw.githubusercontent.com/onyx-dot-app/onyx/main/backend/AGENTS.md

## Backend layout (directory listing of backend/)
`alembic`, `alembic_tenants`, `ee`, `generated`, `lint`, `model_server`, `onyx`, `requirements`, `scripts`, `shared_configs`, `tests`, plus Dockerfile, Dockerfile.model_server, pytest.ini, supervisord.conf, uv.lock. Source: https://api.github.com/repos/onyx-dot-app/onyx/contents/backend
- `onyx/` is Community core; `ee/` mirrors its layout for Enterprise (AGENTS.md).
- DB queries only in `backend/onyx/db` (or `backend/ee/onyx/db`); API routes in `server/`; prompts in `prompts/`; Pydantic models in `models.py`; Celery tasks under `background/celery/tasks/`. Sources: backend/AGENTS.md, CONTRIBUTING.md.
- Import boundaries are enforced via `lint/import_boundaries.toml`: `onyx` cannot import `ee` (use `fetch_versioned_implementation` or `fetch_ee_implementation_or_noop`); connectors cannot import each other. Source: backend/AGENTS.md.
- Cache access goes through `CacheBackend` (`get_cache_backend()`), never raw Redis, so Postgres-backed cache deployments work. Source: backend/AGENTS.md.

## Connectors (`backend/onyx/connectors`)
- 68 entries: one directory per source (airtable, asana, confluence, github, google_drive, jira, notion, salesforce, slack, sharepoint, web, zendesk, ... ), plus `interfaces.py`, `factory.py`, `registry.py`, `models.py`, `connector_runner.py`, `exceptions.py`. Source: https://api.github.com/repos/onyx-dot-app/onyx/contents/backend/onyx/connectors
- Flows: Load, Poll, Slim (ID-only, for pruning), Event-based (unused by background job). Interfaces: `LoadConnector`, `PollConnector`, `CheckpointedConnector`, `CheckpointedConnectorWithPermSync`. Source: https://raw.githubusercontent.com/onyx-dot-app/onyx/main/backend/onyx/connectors/README.md
- Adding a connector touches `DocumentSource` in `backend/onyx/configs/constants.py`, `factory.py`, `web/src/lib/sources.ts` (`SOURCE_METADATA_MAP`), `web/src/lib/connectors/connectors.ts` (`connectorConfigs`) (same README).

## Frontend (web/src top level)
`app`, `components` (legacy), `ee`, `hooks`, `i18n`, `layouts`, `lib`, `providers`, `refresh-components`, `sections`, `views`. Source: https://api.github.com/repos/onyx-dot-app/onyx/contents/web/src
- Component priority: `web/lib/opal/src` (`@opal/*`), then `web/src/refresh-components/`, then `sections/` and `layouts/`. Never import from `web/src/components/`. Source: https://raw.githubusercontent.com/onyx-dot-app/onyx/main/web/AGENTS.md
- Craft sandbox (k8s pods, sandbox-proxy) exists per tests README: https://raw.githubusercontent.com/onyx-dot-app/onyx/main/backend/tests/README.md

## Docs
`documentation/` is Mintlify (docs.onyx.app): admins, deployment, developers, security, overview, agent-wiki. Source: https://api.github.com/repos/onyx-dot-app/onyx/contents/documentation

## UNVERIFIED
- Internal structure of `backend/onyx/` subpackages and `backend/ee/onyx/` (listing requests failed).
- `.agents/feature-map/` contents (referenced by AGENTS.md; not read).
