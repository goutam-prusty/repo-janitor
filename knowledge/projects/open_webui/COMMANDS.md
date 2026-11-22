# Open WebUI - Commands

> AUTONOMOUS MODIFICATION DISABLED: license/branding conditions pending review. Only the "Allowed" table may be run, and only in a scratch copy supplied by a human. Cost: low = seconds, medium = minutes, high = heavy download/build.

## Allowed (strict allowlist)
| Command | Purpose | Working dir | Cost | Modifies files | External services | Source |
|---|---|---|---|---|---|---|
| `ruff format --check . --exclude .venv --exclude venv` | Backend format check (read-only) | repo root | low | no | none (needs ruff installed) | https://raw.githubusercontent.com/open-webui/open-webui/main/.github/workflows/backend.yaml |
| `ruff check --select=F --ignore=F401,F403,F405,F541,F811,F841 --output-format=github .` | Backend pyflakes check (no `--fix`) | repo root | low | no | none | same |
| `npm run check` | `svelte-kit sync && svelte-check --tsconfig ./tsconfig.json` type check | repo root | medium | `svelte-kit sync` writes `.svelte-kit/` (generated) | none after install | https://raw.githubusercontent.com/open-webui/open-webui/main/package.json |
| `npm run test:frontend` | `vitest --passWithNoTests` unit tests | repo root | medium | no | none after install | package.json URL, frontend.yaml |

Prerequisite for the npm commands: dependencies already installed (`npm ci --force` is what CI uses; it is a network/disk-heavy step, see below).

## Not allowed by default (need explicit human approval)
| Command | Why blocked | Source |
|---|---|---|
| `npm install` / `npm install --force` / `npm ci --force` | Large download; `npm install` may rewrite `package-lock.json` | frontend.yaml, development page |
| `npm run build` / `build:watch` | Runs `pyodide:fetch` (network), heavy, CI uses 8 GB heap | package.json, frontend.yaml |
| `npm run dev`, `dev:5050`, `npm run preview` | Long-running servers; `dev` also runs `pyodide:fetch` | package.json |
| `npm run pyodide:fetch` (`node scripts/prepare-pyodide.js`) | Downloads assets (network) | package.json |
| `npm run format` / `ruff format .` / `format:backend` | Rewrite many files | package.json, backend.yaml |
| `npm run i18n:parse` | Rewrites locale files | package.json |
| `npm run lint` / `lint:frontend` | `eslint . --fix` modifies files; `lint` chains backend pylint | package.json |
| `npm run lint:backend` (`pylint backend/`) | Dependency availability unknown | package.json |
| `npm run cy:open` | Interactive Cypress GUI, needs running app | package.json |
| `pip install -r requirements.txt -U` | Heavy ML dependencies, network | development page |
| `sh dev.sh` (in `backend/`) | Starts uvicorn with `--reload` on port 8080; needs `WEBUI_SECRET_KEY`; creates a local DB/data | https://docs.openwebui.com/getting-started/advanced-topics/development, https://raw.githubusercontent.com/open-webui/open-webui/main/backend/dev.sh |
| `backend/update-locks.sh` | Rewrites lock/requirements files | backend.yaml |
| `make install/start/startAndBuild/stop/update/remove` | Docker compose operations; `update` also runs `git pull` and updates Ollama models | https://raw.githubusercontent.com/open-webui/open-webui/main/Makefile |
| `git clone`, `git checkout dev`, any git push/PR | Cloning is out of scope here; never push upstream | development page |

## Setup facts
- Prereqs: Python 3.11 or 3.12 (not 3.13), Node 20.19+ or 22.13+ (https://docs.openwebui.com/getting-started/advanced-topics/development).
- Frontend dev port 5173, backend 8080 (same URL).
- If npm warns about compatibility, docs suggest `--force`; if memory errors, `NODE_OPTIONS=--max-old-space-size=4096` (same URL).

## UNVERIFIED
- Any pytest command (none documented).
- Whether `npm run test:frontend` and `npm run check` pass on a clean install, and their runtime.
- Exact contents of `backend/update-locks.sh` and `backend/start.sh`.
- Whether `ruff` version must match `>=0.15.5` locally (CI installs `ruff>=0.15.5`).
