# RAGFlow - Architecture

All claims from AGENTS.md (https://raw.githubusercontent.com/infiniflow/ragflow/main/AGENTS.md) unless otherwise cited.

## Runtime
- One Go binary `bin/ragflow_server` runs DB migrations, starts Admin, initializes the superuser, waits for API readiness, then starts Ingestor, Syncer, Chatter (https://raw.githubusercontent.com/infiniflow/ragflow/main/docs/develop/launch_ragflow_from_source.md).
- Entry points: `cmd/ragflow_server.go` (modes: API, admin, ingestor, syncer) and `cmd/ragflow-cli.go` (CLI). `cmd/` also holds `args_test.go`, `ragflow_server_*_test.go` (deepdoc, earlyboot, integration, pprof) and `stub.go` (https://api.github.com/repos/infiniflow/ragflow/contents/cmd).
- Default ports: API 9380, Admin 9381 (launch doc above).

## `internal/` packages (28 dirs listed)
Directory names: admin, agent, agentic_rag, binding, channels, cli, common, compliance, dao, deepdoc, engine, entity, handler, harness, ingestion, mcp, modelcontext, observability, parser, permission, rag, router, server, service, storage, syncer, tokenizer, utility, plus `development.md` (https://api.github.com/repos/infiniflow/ragflow/contents/internal).

Documented roles (AGENTS.md):
- `agent/` agent runtime and canvas execution; `admin/` admin routes/handlers/services.
- `binding/cpp/` C++ tokenizer binding built by `build.sh`.
- `dao/` persistence (GORM); migrations live in `internal/dao/migration.go`.
- `deepdoc/` DeepDoc integrations (native PDF/DOCX parsing); model assets in `internal/rag/res/deepdoc/`.
- `engine/` search backends (Elasticsearch, Infinity).
- `ingestion/` pipeline, canvas adapter, components; `parser/` parser and chunk libraries.
- `handler/`, `router/`, `server/`, `service/` HTTP layer and business logic; `storage/` backends plus in-memory test doubles; `syncer/` file sync connectors; `rag/`, `harness/` retrieval logic and runtime harness.
- `internal/ingestion`, `internal/parser`, `internal/deepdoc` are called out as actively refactored.

## Data layer
- Go (GORM) and legacy Python (Peewee) share one DB schema; indexes are reconciled by column set, not name; do not rename indexes in migrations; some constraints exist only in `internal/dao/migration.go` (AGENTS.md).
- Backing services: MySQL, Elasticsearch or Infinity, MinIO, NATS, Kvrocks, ClickHouse (launch doc above).

## Frontend
- `web/`: React 18, TypeScript, Vite; requests flow hooks (`src/hooks/`) -> services (`src/services/`) -> `src/utils/next-request.ts`; enterprise overlays via `@/ee` aliases resolving to `src/ee-stub/` in OSS (https://raw.githubusercontent.com/infiniflow/ragflow/main/web/AGENTS.md).
- Vite proxies `/api` and `/v1` to 9380 and `/api/v1/admin` to 9381 (launch doc).

## Python SDK
- `sdk/python/ragflow_sdk/` contains `__init__.py`, `ragflow.py` and `modules/` (https://api.github.com/repos/infiniflow/ragflow/contents/sdk/python/ragflow_sdk). A client over the HTTP API; depends on `requests` and `beartype` (sdk pyproject).

## Tests layout
- `test/testcases/{test_sdk_api,test_http_api}` against a live stack; `test/{api,benchmark,fixtures,integration,playwright,testcases}` dirs; also `test_cajal_template_unit.py`, `test_check_files.py` (https://api.github.com/repos/infiniflow/ragflow/contents/test).

## UNVERIFIED
- Contents of `internal/` subpackages beyond AGENTS.md descriptions; whether `api/`, `rag/` are truly deleted (inferred from root listing only); contents of `internal/development.md` (fetch was rate limited).
