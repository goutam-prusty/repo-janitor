# RAGFlow - Commands Allowlist

Only commands read in upstream files appear here. "Allowed" means an agent may run it by default; everything else needs explicit human approval. Paths are relative to the repo root unless stated. Nothing here was executed by the researcher.

| Command | Purpose | Working dir | Cost | Modifies files | Needs ext. services | Default | Source |
|---|---|---|---|---|---|---|---|
| `cd web && npm install` | Install frontend deps | `web/` | medium | yes (node_modules) | no (network) | allowed | https://raw.githubusercontent.com/infiniflow/ragflow/main/web/AGENTS.md |
| `npm run lint` | oxlint on `src` | `web/` | low | no | no | allowed | https://raw.githubusercontent.com/infiniflow/ragflow/main/web/package.json |
| `npm run format:check` | oxfmt check only | `web/` | low | no | no | allowed | same |
| `npm run type-check` | `tsc --noEmit` | `web/` | medium | no | no | allowed | same |
| `npm run test` | Jest with coverage (`--no-cache --coverage`) | `web/` | medium | yes (coverage output) | no | allowed | same |
| `npx oxfmt --check <files>` | Verify formatting of files | `web/` | low | no | no | allowed | https://raw.githubusercontent.com/infiniflow/ragflow/main/web/AGENTS.md |
| `npm run format` | oxfmt write on `src` | `web/` | low | yes | no | allowed on touched files only (it formats all of src; prefer `npx oxfmt <files>`) | web/package.json |
| `npm run build` | Production build | `web/` | high | yes | no | not-allowed-by-default | web/package.json |
| `npm run dev` | Vite dev server | `web/` | medium | no | yes (Go backend for API) | not-allowed-by-default | launch doc |
| `bash build.sh --test ./internal/<pkg>/...` | Package-scoped Go unit tests | repo root | medium | yes (build artifacts) | no, but needs native libs/toolchain (clang 20, lld 20, CMake) | not-allowed-by-default unless toolchain verified present | https://raw.githubusercontent.com/infiniflow/ragflow/main/AGENTS.md |
| `bash build.sh --test` | All Go unit tests | repo root | high | yes | no (native libs) | not-allowed-by-default | AGENTS.md |
| `bash build.sh --go` / `--all` | Build Go server / plus native | repo root | high | yes | no (native libs) | not-allowed-by-default | AGENTS.md; launch doc |
| `./bin/ragflow_server --help` | Confirm binary parses args | repo root | low | no | no | allowed if binary already built | launch doc |
| `bash build.sh --test-integration ./...`, `--test-e2e`, `--test-manual`, `--test-all` | Integration, e2e, manual tiers | repo root | high | yes | yes | not-allowed | AGENTS.md |
| `uv run tools/scripts/download_dev_deps.py` | Download native libs and models | repo root | high | yes (home dir, internal/rag/res) | yes (network) | not-allowed | launch doc |
| `uv sync --python 3.13 --only-group test --no-default-groups --frozen` | Python test env | repo root | medium | yes (.venv) | no (network) | allowed in sandbox | https://raw.githubusercontent.com/infiniflow/ragflow/main/test/README.md |
| `python run_tests.py -t <file>` | Pytest wrapper for `test/unit_test` | repo root | low-medium | no (yes with `-c`) | no | allowed only if the target file exists (UNVERIFIED dir) | https://raw.githubusercontent.com/infiniflow/ragflow/main/run_tests.py |
| `pytest -s --tb=short --level=p2 test/testcases/test_sdk_api` (and `test_http_api`) | SDK/HTTP API tests | repo root | high | no | yes (full stack) | not-allowed | test/README.md |
| `docker compose -f docker/docker-compose.yml up -d` / `down -v` | Start/stop stack | repo root | high | yes | yes | not-allowed | test/README.md |
| `docker compose --env-file docker/.env -f docker/docker-compose-base.yml up -d --wait es01 mysql minio nats kvrocks clickhouse` | Dependency services | repo root | high | yes | yes | not-allowed | launch doc |
| `sudo sysctl -w vm.max_map_count=262144` | ES kernel setting | any | low | yes (system) | no | not-allowed (system change) | launch doc |
| `git ... lefthook` hooks run on commit; CI uses `LEFTHOOK_CHECK_ONLY=1` | Pre-commit checks | repo root | low | yes (fixes) unless check-only | no | allowed via commit; never `--no-verify` | https://raw.githubusercontent.com/infiniflow/ragflow/main/lefthook.yml |
| `ruff check <file>` / `ruff format --check <file>` | Python lint/format (ruff configured, line length 200) | repo root | low | no | no | allowed (invocation form inferred from pyproject and lefthook; flags UNVERIFIED) | pyproject.toml |
| `gofmt -l <files>` | Go format check | repo root | low | no | no | allowed (invocation inferred from lefthook; UNVERIFIED) | lefthook.yml |

## Notes
- AGENTS.md says to use `build.sh`, not raw `go` commands, for the Go backend.
- Source builds require Ubuntu 24.04 x86_64; macOS unsupported for the Go backend (launch doc).
- AGENTS.md and the launch doc disagree on the path of the second downloader (`ragflow_deps/download_deps.py` vs `deps/download_deps.py`); verify before running.
