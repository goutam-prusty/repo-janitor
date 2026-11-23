# AnythingLLM - Restricted Areas

Classification here is a conservative policy for this janitor. Where the upstream repo states a rule, it is cited; otherwise the area is restricted because the files exist and touch sensitive behavior (marked "janitor policy"). No changes in these areas without explicit human approval.

## Explicit upstream restrictions
- Permission system for custom roles: PRs changing it are rejected; fork instead (https://raw.githubusercontent.com/Mintplex-Labs/anything-llm/master/CONTRIBUTING.md).
- Feature work without maintainer approval on the issue (CONTRIBUTING.md).
- Dedicated LLM provider integrations for OpenAI-compatible services (CONTRIBUTING.md).
- `server/storage/documents`: do not add files manually; manage through the frontend (https://raw.githubusercontent.com/Mintplex-Labs/anything-llm/master/server/storage/documents/DOCUMENTS.md).
- Issue label `core-team-only` exists, e.g. #7272 (https://github.com/Mintplex-Labs/anything-llm/issues/7272 via https://api.github.com/repos/Mintplex-Labs/anything-llm/issues?state=open&per_page=15).

## Restricted (janitor policy), with the evidence of existence
| Area | Evidence | Why restricted |
|---|---|---|
| Vector DB provider internals: `server/utils/vectorDbProviders/*` | LanceDB adapter read; note "[DO NOT REMOVE]" about the `text` key (https://raw.githubusercontent.com/Mintplex-Labs/anything-llm/master/server/utils/vectorDbProviders/lance/index.js) | Data-integrity risk across namespaces/vectors |
| Auth / JWT: `server/utils/middleware/validatedRequest.js`, JWT_SECRET, SIG_KEY, SIG_SALT, AUTH_TOKEN | https://raw.githubusercontent.com/Mintplex-Labs/anything-llm/master/server/utils/middleware/validatedRequest.js ; https://raw.githubusercontent.com/Mintplex-Labs/anything-llm/master/server/.env.example | Security-critical |
| Multi-user: `server/models/user.js`, `invite.js`, `workspaceUsers.js`, `temporaryAuthToken.js`, `passwordRecovery.js`, `server/endpoints/admin.js`, `invite.js` | https://api.github.com/repos/Mintplex-Labs/anything-llm/contents/server/models ; https://api.github.com/repos/Mintplex-Labs/anything-llm/contents/server/endpoints | Role/permission logic |
| System settings: `server/models/systemSettings.js`, `server/endpoints/system.js`, `server/utils/helpers/updateENV.js` | same listings; helpers listing https://api.github.com/repos/Mintplex-Labs/anything-llm/contents/server/utils/helpers | Writes configuration/env |
| Prisma migrations and schema: `server/prisma/migrations`, `schema.prisma`, `seed.js` | https://api.github.com/repos/Mintplex-Labs/anything-llm/contents/server/prisma?ref=master | Irreversible DB changes; `prisma:reset` truncates DB |
| Secrets handling: any `.env*`, `STORAGE_DIR`, API keys (`apiKeys.js`, `browserExtensionApiKey.js`) | server/.env.example summary; models listing | Never read/print/commit secret values |
| Browser-extension submodule: `browser-extension/` | https://raw.githubusercontent.com/Mintplex-Labs/anything-llm/master/.gitmodules (separate repo anythingllm-extension) | Separate repo; also `server/endpoints/browserExtension.js` |
| Embed submodule: `embed/` | .gitmodules (separate repo anythingllm-embed, branch main) | Separate repo; also `server/endpoints/embed*` |
| Docker / cloud deployment / CI release workflows: `docker/`, `cloud-deployments/`, `.github/workflows/build-and-push-image*.yaml` | root listing and workflows listing | Release and publishing impact (janitor policy) |
| Agents / MCP execution: `server/utils/agents`, `server/utils/MCP`, `server/utils/agents/aibitat/plugins/sql-agent/SQLConnectors` | verified in a clone at 472b1e3: `git ls-files` shows 5 files there (no `server/utils/SQLConnectors` exists; `server/__tests__/utils/SQLConnectors/` is a test directory and stays allowed) | | Executes external tools/DB queries (janitor policy) |

## Operational cautions
- Do not run `yarn prisma:reset` or `prisma:migrate` casually (root package.json: https://raw.githubusercontent.com/Mintplex-Labs/anything-llm/master/package.json).
- Telemetry (PostHog) is configurable via `DISABLE_TELEMETRY` (README); do not change defaults.

## UNVERIFIED
- Contents of `SECURITY.md` (not read).
- Whether additional paths (e.g. `extras/`, `collector/extensions`) have special restrictions.

## RESTRICTED_PATH_GLOBS
Machine-readable: enforced by code (Repo Janitor refuses to read, send, or edit any matching file, whatever the repository config allows).
```
server/prisma/**
server/utils/vectorDbProviders/**
server/utils/http/**
server/utils/middleware/**
server/utils/agents/**
server/utils/MCP/**
server/utils/agents/aibitat/plugins/sql-agent/SQLConnectors/**
server/utils/helpers/updateENV.js
server/models/systemSettings.js
server/models/user.js
server/models/invite.js
server/models/workspaceUsers.js
server/models/temporaryAuthToken.js
server/models/passwordRecovery.js
server/models/apiKeys.js
server/models/browserExtensionApiKey.js
server/endpoints/admin.js
server/endpoints/invite.js
server/endpoints/system.js
server/endpoints/browserExtension.js
server/endpoints/embed*
server/endpoints/embed/**
docker/**
cloud-deployments/**
embed/**
browser-extension/**
**/.env*
server/storage/**
```
