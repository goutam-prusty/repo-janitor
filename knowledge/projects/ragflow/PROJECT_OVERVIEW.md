# RAGFlow - Project Overview

Research date: 2026-11-21. Upstream: https://github.com/infiniflow/ragflow (branch `main`, Apache-2.0).
Research limits: github.com `/tree/` pages were blocked by robots; the GitHub contents API and raw.githubusercontent.com were used instead. Fetching hit a rate limit near the end, so some items are under UNVERIFIED.

## What it is
- Open-source RAG engine that combines retrieval with agent capabilities; the repo description calls it an "agent-native database" / context infrastructure (https://github.com/infiniflow/ragflow).
- Features listed in the README: deep document understanding, template-based chunking with human-reviewable visualization, knowledge compilation artifacts (wikis, graphs, trees, mind maps), agentic retrieval with Low/Medium/High/Ultra thinking modes, grounded citations, many input formats, configurable LLM/embedding models, fused multi-recall re-ranking, APIs (https://raw.githubusercontent.com/infiniflow/ragflow/main/README.md).
- Cloud offering exists at cloud.ragflow.io (README, same URL).
- License: Apache-2.0 per the repo page (https://github.com/infiniflow/ragflow). The LICENSE text itself was not read (see UNVERIFIED).

## Current state of the codebase (important)
- The open-source server is a single Go process hosting Admin, API, Ingestor, Syncer and Chatter services (https://raw.githubusercontent.com/infiniflow/ragflow/main/README.md).
- AGENTS.md states a Go-only migration is in progress: Python code (`api/`, `rag/`, `deepdoc/`, Python `agent/`, `sdk/python/`, `test/`) is labeled legacy and pending deletion (https://raw.githubusercontent.com/infiniflow/ragflow/main/AGENTS.md).
- The root directory listing did not show `api/`, `rag/`, `deepdoc/` or `agent/` folders, while it did show `cmd/`, `internal/`, `sdk/python`, `test`, `web`, `docker`, `conf`, `deps`, `tools`, `scripts`, `example`, `bin`, `docs`, `.agents`, `.github` (https://github.com/infiniflow/ragflow). So the Python server dirs appear already removed; `sdk/python` and `test` still exist.
- Root files: `Dockerfile*`, `build.sh`, `build_ee.sh`, `go.mod`, `pyproject.toml`, `uv.lock`, `run_tests.py`, `lefthook.yml`, `codecov.yml`, `AGENTS.md`, `LICENSE`, multilingual READMEs (same URL).

## Default ports and dependencies
- API 9380, Admin 9381, frontend dev server 9222 (https://raw.githubusercontent.com/infiniflow/ragflow/main/docs/develop/launch_ragflow_from_source.md).
- Needs Elasticsearch or Infinity, MySQL, MinIO, NATS, Kvrocks (and ClickHouse in the source-launch compose list) (README and launch doc above).

## Sub-projects
| Part | Location | Language |
|---|---|---|
| Server, CLI | `cmd/`, `internal/` | Go (CGO + C++ tokenizer binding) |
| Web UI | `web/` | React/TypeScript/Vite |
| Python SDK | `sdk/python` (package `ragflow-sdk` 1.0.0) | Python 3.13 (https://raw.githubusercontent.com/infiniflow/ragflow/main/sdk/python/pyproject.toml) |
| Tests | `test/` | Python pytest (HTTP/SDK API), plus Go tests in-tree |

## Maintenance posture for an agent
Treat this as a fast-moving, large project mid-migration. Prefer tiny, isolated, well-verified changes. See ALLOWED_TASKS.md and RESTRICTED_AREAS.md.
