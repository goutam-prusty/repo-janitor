# Open WebUI - Tech Stack

## Backend (https://raw.githubusercontent.com/open-webui/open-webui/main/pyproject.toml)
- Python `>= 3.11, < 3.13.0a1` (3.11 and 3.12 classifiers); docs say 3.13 not supported (https://docs.openwebui.com/getting-started/advanced-topics/development).
- Build backend Hatchling; version is dynamic from `package.json`.
- Web: fastapi 0.136.3, uvicorn 0.54.0, pydantic 2.13.4, python-socketio 5.16.2.
- DB: sqlalchemy 2.0.50, alembic 1.18.4, aiosqlite 0.22.1, psycopg 3.3.4, redis 8.0.1.
- HTTP: httpx, aiohttp 3.14.5 (comment: do not update to 3.13.3), requests.
- Auth/security: cryptography, PyJWT, authlib, argon2-cffi.
- LLM: openai 2.29.0, anthropic 0.86.0, langchain-core, mcp 2.3.0.
- Vector/ML: chromadb 1.5.9, transformers, sentence-transformers, onnxruntime.
- Docs: pandas, pypdf, python-docx, beautifulsoup4.
- Extras: `postgres`, `mariadb`, `unstructured`, `all` (playwright, elasticsearch, qdrant-client, weaviate-client, pymilvus, pinecone, oracledb, ...).
- Dev deps: `pytest-asyncio>=1.0.0`, `ruff>=0.15.5`. No `[tool.pytest]` section.
- Ruff: line length 120, single quotes, rules E,F,W,I,UP,C90,Q,ICN; mccabe max 10; Google docstrings; bans `ast` and `datetime` imports (datetime must be aliased `dt`). Black: line length 120, skip string normalization. Codespell configured.
- Lock tooling: `uv.lock`, `backend/update-locks.sh`, uv 0.12.10 in CI (https://raw.githubusercontent.com/open-webui/open-webui/main/.github/workflows/backend.yaml).

## Frontend (https://raw.githubusercontent.com/open-webui/open-webui/main/package.json)
- Node `>=18.13.0 <=22.x.x`; docs recommend Node 20.19+ or 22.13+; CI uses Node 22.
- Svelte ^5.53.10, SvelteKit ^2.5.27, Vite ^5.4.21, TypeScript ^5.5.4, Tailwind ^4, bits-ui ^2.
- Notable libs: tiptap, mermaid, katex, shiki, pyodide, socket.io-client, yjs, i18next, vega/vega-lite, @xterm/xterm.
- Lint/format: eslint ^8.56, prettier ^3.3.3 (+svelte plugin), svelte-check.
- Tests: vitest ^1.6.1, cypress ^13.15.0.
- Config files at root: `.eslintrc.cjs`, `.prettierrc`, `.pre-commit-config.yaml`, `.npmrc` (https://github.com/open-webui/open-webui).

## Deployment
- Docker image tags `:main`, `:slim`, `:cuda`, `:ollama`, `:dev`; `Dockerfile`, compose variants (https://github.com/open-webui/open-webui).
- Makefile wraps docker compose (https://raw.githubusercontent.com/open-webui/open-webui/main/Makefile).

## CI (see https://api.github.com/repos/open-webui/open-webui/contents/.github/workflows)
Workflows present: backend.yaml, docker.yaml, frontend.yaml, issue-label.yaml, regression.yaml, release-pypi.yml, release.yml; disabled: codespell, lint-backend, lint-frontend.

## UNVERIFIED
- Contents of `backend/requirements.txt` and `requirements-slim.txt` (not read).
- Dockerfile base images.
- Whether `pylint` (used by `npm run lint:backend`) is installed anywhere in dev deps.
