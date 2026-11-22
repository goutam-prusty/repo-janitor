# RAGFlow - Restricted Areas

Agents must not modify these without explicit human approval. Evidence for the rules is cited per row.

| Area | Paths (observed) | Why restricted |
|---|---|---|
| Indexing / ingestion | `internal/ingestion/`, `internal/parser/`, `internal/deepdoc/`, `internal/rag/res/deepdoc/` | Called out as actively refactored; DeepDoc model assets and packaging must change together (https://raw.githubusercontent.com/infiniflow/ragflow/main/AGENTS.md) |
| Retrieval infrastructure | `internal/engine/` (Elasticsearch, Infinity), `internal/rag/`, `internal/harness/`, `internal/agentic_rag/` | Backs search; needs live engines to validate (AGENTS.md; https://api.github.com/repos/infiniflow/ragflow/contents/internal) |
| Core architecture | `cmd/`, `internal/server/`, `internal/router/`, `internal/service/`, `internal/handler/`, `internal/dao/`, `internal/entity/`, `internal/permission/`, `internal/agent/` | Server bootstrap, API contracts, auth/permissions |
| Go internal services (all) | everything under `internal/` | Complex CGO/native build; maintainers' strict conventions; CI excludes some packages (`internal/storage`, `internal/handler`) from the default unit run (sep-tests.yml) |
| Native/C++ build | `build.sh`, `build_ee.sh`, `internal/binding/`, `deps/`, `tools/scripts/download_dev_deps.py` | Linker/compiler sensitivity (LLD 20 required; wrong linker crashes before `main`) (AGENTS.md) |
| Database / migrations | `internal/dao/migration.go`, GORM models | Go and Python share one schema; index names must not be renamed; some constraints exist only in migration.go (AGENTS.md) |
| Deployment / docker | `docker/`, `Dockerfile*`, `conf/`, `.env` files, compose files | Port alignment with Go services and Vite proxy required (AGENTS.md) |
| CI / release | `.github/workflows/*` (`release.yml`, `release-python.yml`, `sep-tests.yml`, `serenedb.yml`), `codecov.yml`, `lefthook.yml` | Release and gating pipelines |
| Dependency locks and manifests | `go.mod`, `go.sum`, `uv.lock`, `pyproject.toml` dependency sections, `web/package.json`/lockfile | Security pins in `[tool.uv]` constraints; version coupling |
| Frontend base UI | `web/src/components/ui/` | Requires explicit approval per web/AGENTS.md |
| Frontend enterprise overlay | `src/ee-stub/`, `@/ee` alias config, `src/locales/config.ts`, `src/utils/api.ts` merge calls | Edition selection is build-time (web/AGENTS.md) |
| Legacy Python being removed | `sdk/python`, `test/`, any remaining `api/` `rag/` `deepdoc/` | Pending deletion; do not extend (AGENTS.md); small test/doc fixes only if explicitly requested |
| Secrets/auth config | `.env*`, `conf/service_conf.yaml`, credential or token handling code | Never touch or print |
| LICENSE / notices | `LICENSE`, file headers | Apache-2.0; keep intact |

## Hard prohibitions
- No `--no-verify` on commits (web/AGENTS.md).
- Do not add Python shims, dual backends or compatibility wrappers (AGENTS.md).
- Do not run integration, e2e or docker compose flows by default (see COMMANDS.md).
- Do not rewrite history of someone else's PR without keeping the original author (AGENTS.md).
- Do not touch dependency versions to "fix" vulnerabilities without a human decision.

## Verified against a real clone (2026-11-22, `main` @ d6fd68a)
- Root contains `internal/` (3,673 files, 3,346 of them Go; subtrees include ingestion, service, agent, entity, deepdoc, harness, parser, engine, binding, dao), `cmd/` (8 files), `conf/`, `deps/`, `docker/`, `sdk/python/` (22 files), `test/` (159 files), `tools/`, `web/` (2,108 files), `docs/`.
- `api/`, `rag/` and `deepdoc/` as top-level directories do **not** exist any more: the Python backend was removed. `internal/**`, `cmd/**`, `sdk/python/**`, `test/**`, `tools/**` and `scripts/**` are restricted for Repo Janitor.
- Safe candidate areas that exist: `docs/**`, `web/src/utils/**` (45 files, with an `__tests__` folder) and `web/src/**/__tests__/**` (jest/TSX tests exist). Web scripts verified in `web/package.json`: `lint` (`oxlint src`), `format:check` (`oxfmt --check src`), `type-check` (`tsc --noEmit`), `test` (`jest --no-cache --coverage`; writes coverage output, so it is not part of the default baseline).
