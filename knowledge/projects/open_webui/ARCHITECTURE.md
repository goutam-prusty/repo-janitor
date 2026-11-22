# Open WebUI - Architecture

## High level
- Two parts: a SvelteKit frontend in `src/` and a FastAPI Python backend in `backend/open_webui/` (https://github.com/open-webui/open-webui, https://raw.githubusercontent.com/open-webui/open-webui/main/package.json).
- Python wheel is built with Hatchling from the `backend` source and force-includes `CHANGELOG.md` and the frontend build (https://raw.githubusercontent.com/open-webui/open-webui/main/pyproject.toml).
- Entry point `open-webui = "open_webui:app"` (same URL).

## Backend layout (`backend/open_webui/`)
Files: `__init__.py`, `alembic.ini`, `config.py`, `constants.py`, `env.py`, `events.py`, `functions.py`, `main.py`, `tasks.py`. Dirs: `data`, `internal`, `migrations`, `models`, `retrieval`, `routers`, `socket`, `static`, `storage`, `tools`, `utils` (https://api.github.com/repos/open-webui/open-webui/contents/backend/open_webui).
Other `backend/` items: `dev.sh`, `start.sh`, `start_windows.bat`, `requirements.txt`, `requirements-slim.txt`, `.dockerignore` (https://api.github.com/repos/open-webui/open-webui/contents/backend).

## main.py (first ~100k chars read)
- FastAPI app titled "Open WebUI"; `/docs` and `/openapi.json` only when `ENV == 'dev'` (https://raw.githubusercontent.com/open-webui/open-webui/main/backend/open_webui/main.py).
- Lifespan startup: event loop/thread pool, config seeding, MFA validation, RAG embedding/reranking init, license lookup, admin creation from env vars, safe-mode function deactivation, Redis + background tasks, model prefetch (same URL).
- Middleware: `AuditLoggingMiddleware` (conditional), `CompressMiddleware` (optional), `AppHTTPMiddleware`, `CORSMiddleware` (same URL).
- Socket.IO mounted at `/ws` (same URL).
- Routers: `/ollama`, `/openai`, and under `/api/v1/`: pipelines, tasks, images, audio, retrieval, configs, auths, auths/mfa, users, channels, chats, notes, models, notifications, knowledge, prompts, tools, skills, memories, folders, groups, files, functions, evaluations, utils, terminals, automations, calendars; conditional analytics and `scim/v2` (same URL).
- Inline endpoints include chat completions, embeddings, an Anthropic-compatible `/api/message`, task endpoints and `/api/config` (same URL).

## Data layer
- SQLAlchemy 2.x + Alembic migrations (`backend/open_webui/migrations`), aiosqlite/psycopg, Redis optional (https://raw.githubusercontent.com/open-webui/open-webui/main/pyproject.toml).
- Vector DB clients are optional extras (chromadb core; qdrant, milvus, pinecone, etc. in `all` extra) (same URL).

## Frontend (`src/`)
- Contains `app.css`, `app.d.ts`, `app.html`, `tailwind.css`, `lib/`, `routes/` (https://api.github.com/repos/open-webui/open-webui/contents/src).
- i18n locales live under `src/lib/i18n/locales/` with `languages.json` (https://docs.openwebui.com/contributing/).

## Ports
- Dev frontend http://localhost:5173, backend http://localhost:8080 (https://docs.openwebui.com/getting-started/advanced-topics/development).
- Ollama requests proxied through backend `/ollama` to `OLLAMA_BASE_URL` (https://raw.githubusercontent.com/open-webui/open-webui/main/TROUBLESHOOTING.md).

## UNVERIFIED
- Contents of `routers/`, `models/`, `utils/`, `retrieval/` (listings returned errors).
- Last ~26k chars of `main.py` (including static mount).
- Frontend `src/lib` and `src/routes` substructure.
- Meaning of `crypto/encryption` and `docs` directories at root.
