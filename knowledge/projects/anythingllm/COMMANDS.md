# AnythingLLM - Commands (strict allowlist)

Only commands read in the sources are listed. Anything not in this table is NOT allowed. Root scripts: https://raw.githubusercontent.com/Mintplex-Labs/anything-llm/master/package.json (call it ROOT). Cost: low/medium/high (janitor estimate). Working directory is the repo root unless noted.

## Allowed by default
| Command | Purpose | Cwd | Cost | Modifies files | External services | Source |
|---|---|---|---|---|---|---|
| `yarn lint:ci` | Check-only lint of all three packages | root | medium | no | no | https://raw.githubusercontent.com/Mintplex-Labs/anything-llm/master/package.json |
| `cd server && yarn lint:check` | Server eslint check | server | low | no | no | https://raw.githubusercontent.com/Mintplex-Labs/anything-llm/master/server/package.json |
| `cd frontend && yarn lint:check` | Frontend eslint check (`eslint src`) | frontend | low | no | no | https://raw.githubusercontent.com/Mintplex-Labs/anything-llm/master/frontend/package.json |
| `cd collector && yarn lint:check` | Collector eslint check | collector | low | no | no | https://raw.githubusercontent.com/Mintplex-Labs/anything-llm/master/collector/package.json |
| `yarn lint` | eslint --fix across all three packages | root | medium | yes (auto-fix) | no | ROOT; PR template asks to run `yarn lint` and commit (https://raw.githubusercontent.com/Mintplex-Labs/anything-llm/master/pull_request_template.md) |
| `yarn translations:verify` | Verify locale files against English schema | root | low | no | no | ROOT (`cd frontend/src/locales && node verifyTranslations.mjs`) |



## Allowed only with a reason recorded (needs install / writes state)
| Command | Purpose | Cwd | Cost | Modifies files | External services | Source |
|---|---|---|---|---|---|---|
| `yarn test` (runs `jest`) | Run unit tests | root | medium | possibly (CI runs prisma setup first; local DB may be touched) | no known | ROOT; CI https://raw.githubusercontent.com/Mintplex-Labs/anything-llm/master/.github/workflows/run-tests.yaml |

## NOT allowed by default (expensive, stateful or risky)
| Command | Purpose | Cwd | Cost | Modifies files | External services | Source |
|---|---|---|---|---|---|---|
| `yarn setup` | Install deps in 3 packages, copy env files, Prisma generate/migrate/seed | root | high | yes (node_modules, .env files, DB) | npm registry | ROOT; CONTRIBUTING.md |
| `yarn setup:envs` | Copy `.env.example` files without overwrite | root | low | yes (creates .env files) | no | ROOT |
| `yarn prisma:setup` / `prisma:generate` / `prisma:migrate` / `prisma:seed` | Prisma client, migrations, seed | root | medium | yes (DB) | no | ROOT |
| `yarn prisma:reset` | Truncates `server/storage/anythingllm.db` and re-migrates | root | medium | yes (destroys data) | no | ROOT |
| `yarn dev`, `dev:server`, `dev:frontend`, `dev:collector` | Long-running dev servers | root | high | yes (storage) | LLM/vector providers depending on env | ROOT |
| `yarn prod:server`, `yarn prod:frontend` | Production start / frontend build | root | high | yes (build output) | possibly | ROOT |
| `cd server && yarn swagger` | Generate swagger (`node ./swagger/init.js`) | server | medium | yes | no | server/package.json |
| `yarn translations:normalize`, `translations:prune`, `translations:create` | Rewrite locale files; `create` runs translator (`extras/translator`) | root | high | yes | translator likely uses external service (UNVERIFIED) | ROOT |
| `npx prisma migrate deploy ...`, `NODE_ENV=production node index.js &` | Bare-metal deploy steps | server/collector | high | yes | no | https://raw.githubusercontent.com/Mintplex-Labs/anything-llm/master/BARE_METAL.md |

## UNVERIFIED
- Install command for a lint-only or test-only run without full `yarn setup`: CI uses `yarn install --frozen-lockfile` per package (run-tests.yaml, lint.yaml) but this is not in contributor docs; treat as not-allowed-by-default (network).
- Running a single test file: not documented in sources read.
- Docker build command (PR template says to verify Docker build; the command was not read).


## Verified against a real clone (2026-11-22) - read before enabling
- Node: root `.nvmrc` = v24.22.2, `server/.nvmrc` = v18.18.0 (they differ; `server/.nvmrc` is stale: AnythingLLM's CI uses Node 24, so use the ROOT `.nvmrc` for every folder and do not `nvm use` inside `server/`).
- `yarn test` (`jest`) **fails with "Cannot find module" unless dependencies are installed in root AND `server/`** (and collector/frontend for their tests). With only root + server installed and no Prisma client, a full run gave 1110 passed / 63 failed: the failures need Prisma/DB.
- The full passing baseline needs what CI does: `yarn setup:envs` (creates `.env` files, gitignored) and `yarn prisma:setup` (generate + `migrate dev` + seed: creates a local SQLite DB). These modify local files and are **not** allowlisted; the human runs them once.
- Single files work after installs: `npx jest server/__tests__/utils/helpers/<name>.test.js`. Related tests for changed files: `npx jest --findRelatedTests <files>` (used with Repo Janitor's `{changed_files}`).
- `yarn lint:check` in `server/` (`eslint .`) took about 20 s and passed on the clean tree; `frontend` script is `eslint src`; `yarn translations:verify` exists at root.
- Repo Janitor now runs a **baseline** (commands that must pass before any LLM call). Use a baseline that is green on your machine, e.g. `npx jest server/__tests__/utils/helpers` once Prisma is set up.
