# AnythingLLM - Testing Guide

## Framework and config
- Root `package.json` defines `test: jest` and devDependency jest ^29.7.0 (https://raw.githubusercontent.com/Mintplex-Labs/anything-llm/master/package.json).
- Root `jest.config.cjs` only sets `testPathIgnorePatterns: ["/node_modules/"]` (https://raw.githubusercontent.com/Mintplex-Labs/anything-llm/master/jest.config.cjs).
- server/package.json lists no test framework and no jest config; frontend/package.json has no test script (https://raw.githubusercontent.com/Mintplex-Labs/anything-llm/master/server/package.json , https://raw.githubusercontent.com/Mintplex-Labs/anything-llm/master/frontend/package.json). So tests are run from the repo root.

## Where tests live
- `server/__tests__` has dirs `endpoints`, `jobs`, `models`, `utils` (https://api.github.com/repos/Mintplex-Labs/anything-llm/contents/server/__tests__).
- `server/__tests__/models`: documentSyncQueue, embedConfig, memory, modelRouter, systemPromptVariables, user, workspace tests (https://api.github.com/repos/Mintplex-Labs/anything-llm/contents/server/__tests__/models?ref=master).
- `server/__tests__/endpoints`: agentWebsocket.test.js, `api/`, `mobile/` (https://api.github.com/repos/Mintplex-Labs/anything-llm/contents/server/__tests__/endpoints?ref=master).
- `server/__tests__/jobs`: sync-watched-documents-queue.test.js, sync-watched-documents.test.js (https://api.github.com/repos/Mintplex-Labs/anything-llm/contents/server/__tests__/jobs?ref=master).
- `server/__tests__/utils/helpers`: agents, attachments, azureOpenAiModelPref, convertTo, reasoningEffort, resolveTemperature, tiktoken tests plus `chat/` and `modelPricing/` dirs (https://api.github.com/repos/Mintplex-Labs/anything-llm/contents/server/__tests__/utils/helpers?ref=master).
- `collector/__tests__`: dirs `extensions`, `processLink`, `processRawText`, `utils` (https://api.github.com/repos/Mintplex-Labs/anything-llm/contents/collector/__tests__?ref=master).
- Frontend: no test script observed (frontend package.json URL above).

## Style observed
- Example `tiktoken.test.js`: no framework import (Jest globals), `describe`/`it`/`expect(...).toBe(...)`, one CommonJS `require` of the unit under test, no mocks, real token counting (https://raw.githubusercontent.com/Mintplex-Labs/anything-llm/master/server/__tests__/utils/helpers/tiktoken.test.js).
- ESLint for server ignores `__tests__/**` (https://raw.githubusercontent.com/Mintplex-Labs/anything-llm/master/server/eslint.config.mjs).

## CI
- "Run backend tests" workflow triggers on PRs touching `server/**.js` or `collector/**.js`; Node 24; `yarn install --frozen-lockfile` in root, server, collector; then `yarn setup:envs && yarn prisma:setup`, then `yarn test` (https://raw.githubusercontent.com/Mintplex-Labs/anything-llm/master/.github/workflows/run-tests.yaml).
- Lint workflow runs `yarn lint:check` per changed package (https://raw.githubusercontent.com/Mintplex-Labs/anything-llm/master/.github/workflows/lint.yaml).

## Rules from CONTRIBUTING.md
Unit test every bug fix/feature, test error cases, tests must exercise the actual change (https://raw.githubusercontent.com/Mintplex-Labs/anything-llm/master/CONTRIBUTING.md).

## Practical notes
- CI runs `prisma:setup` before tests, which migrates and seeds a local DB (root package.json); some tests may depend on it. Running tests locally therefore may modify `server/storage/anythingllm.db`.
- Not-allowed-by-default for the janitor: `yarn prisma:*`; see COMMANDS.md.

## UNVERIFIED
- Whether a single test file can be run with `yarn test <path>` (standard jest behavior, not read in repo docs).
- Coverage thresholds: none seen in jest.config.cjs.
- Which tests need network or services; contents of most test files were not read.
- Whether collector tests run under root jest successfully without collector deps (CI installs them).


## Verified against a real clone (2026-11-22)
See the matching section in COMMANDS.md: dependencies must be installed in root and server; Prisma setup is needed for a fully green suite; single-file and `--findRelatedTests` runs work. The `submodules` `embed/` and `browser-extension/` are empty in a plain clone. `server/utils/` contains AiProviders, EmbeddingEngines, EmbeddingRerankers, vectorDbProviders-related code, agents, MCP, EncryptionManager, PasswordRecovery and others (listing verified). The Prisma datasource provider could not be confirmed from the schema's generator block; SQLite is inferred from the setup scripts only.
