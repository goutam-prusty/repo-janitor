# RAGFlow - Tech Stack

## Backend (Go)
- Go 1.27+, matching `go.mod`; CGO with native static libs; C++ tokenizer binding; Clang 20, LLD 20, CMake 4.0+, PCRE2 headers (https://raw.githubusercontent.com/infiniflow/ragflow/main/docs/develop/launch_ragflow_from_source.md).
- GORM for persistence (https://raw.githubusercontent.com/infiniflow/ragflow/main/AGENTS.md).
- Build entry: `build.sh` (flags `--all`, `--go`, `--cpp`, `--test`, `--run`, `--strip`, etc.; see COMMANDS.md).
- Go naming rules in `.agents/rules/named.md`: lowercase singular package names, `_test.go` files, `Err` prefix for errors, CamelCase constants, `-er` single-method interfaces, consistent acronym case (https://raw.githubusercontent.com/infiniflow/ragflow/main/.agents/rules/named.md).
- OS support: Ubuntu 24.04 x86_64; the Go backend does not currently support macOS (launch doc).

## Frontend
- React ^18.2, Vite ^7.2, TypeScript, Jest ^29 + jsdom + Testing Library, oxlint, oxfmt, Storybook; Node >=18.20.4 (https://raw.githubusercontent.com/infiniflow/ragflow/main/web/package.json).
- Libraries preferred by project rules: dayjs, ahooks, lodash, react-i18next, tailwind tokens (https://raw.githubusercontent.com/infiniflow/ragflow/main/web/AGENTS.md).

## Python (root pyproject, legacy/tooling/tests)
- `requires-python >=3.13,<3.14`; uv as manager (`uv.lock`) (https://raw.githubusercontent.com/infiniflow/ragflow/main/pyproject.toml).
- About 130 runtime deps (LLM providers, document processing, spaCy, Quart/Flask, ES/OpenSearch/Infinity clients, peewee, etc.).
- Test group: hypothesis, pytest>=8.3.5, pytest-asyncio, pytest-xdist, pytest-cov, pytest-playwright, codecov, and document libs.
- pytest config: `testpaths=["test"]`, markers p0-p3, smoke, auth, asyncio; `asyncio_mode=auto`; `--strict-markers`; warnings as errors except DeprecationWarning.
- Ruff: line length 200, extend ASYNC/ASYNC1 rules, ignore E402.

## Python SDK
- `ragflow-sdk` 1.0.0, Python >=3.13,<3.14, deps `requests`, `beartype`; markers p1/p2/p3 (https://raw.githubusercontent.com/infiniflow/ragflow/main/sdk/python/pyproject.toml).

## Infra
- Docker 24.0.0+, Compose v2.26.1+; services: Elasticsearch (or Infinity), MySQL, MinIO, NATS, Kvrocks, ClickHouse; TEI embedding (`BAAI/bge-small-en-v1.5`) in tests (launch doc; https://raw.githubusercontent.com/infiniflow/ragflow/main/test/README.md).
- Pre-commit via lefthook: ruff, ruff-format, gofmt, whitespace/EOL fixers, yaml/json checks (https://raw.githubusercontent.com/infiniflow/ragflow/main/lefthook.yml).
- CI: GitHub Actions workflows `release-python.yml`, `release.yml`, `sep-tests.yml`, `serenedb.yml` (https://api.github.com/repos/infiniflow/ragflow/contents/.github/workflows).
- Coverage: `codecov.yml` at root (name only observed).
