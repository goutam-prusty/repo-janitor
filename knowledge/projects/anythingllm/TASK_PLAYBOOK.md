# AnythingLLM - Task Playbook

Only evidence-backed items. No TODO/FIXME comments were found in the files I read (lance/index.js, helpers/index.js, server/index.js, validatedRequest.js: each reported none). Code search was blocked (robots / API error), so this list is NOT exhaustive. Every PR still needs a linked issue and a unit test (https://raw.githubusercontent.com/Mintplex-Labs/anything-llm/master/CONTRIBUTING.md).

## Evidence-backed opportunities
1. Documented FIXME: root `eslint.config.js` turns off `react/prop-types` for `frontend/src/**/*.jsx` with a FIXME marker. Source: https://raw.githubusercontent.com/Mintplex-Labs/anything-llm/master/eslint.config.js. Scope: large, wide-touching; needs an issue and maintainer buy-in first. Not a first task.
2. Open bug issue #7310 "[BUG]: Paperless-ngx import fails when a document has no original file name" (no labels at fetch time). Source: https://github.com/Mintplex-Labs/anything-llm/issues/7310. Path: comment to claim, reproduce, fix with test. Code location not yet identified (UNVERIFIED).
3. Test coverage gaps (CORRECTED after inspecting a real clone, 2026-11-22: the suite has 85 `*.test.js` files under `server/__tests__/{endpoints,jobs,models,utils}`, so it is NOT thin overall). What is verified: `server/utils/helpers/numbers.js` (`toNonNegativeNumber`, used by `modelPricing/index.js` and `agents/aibitat/providers/ai-provider.js`) had no unit test; frontend has no test script. Other untested helpers should be confirmed the same way (look for `<name>.test.js`) before proposing work. Earlier sources: Sources: https://api.github.com/repos/Mintplex-Labs/anything-llm/contents/server/__tests__/endpoints?ref=master , https://api.github.com/repos/Mintplex-Labs/anything-llm/contents/server/__tests__/jobs?ref=master , https://raw.githubusercontent.com/Mintplex-Labs/anything-llm/master/frontend/package.json. Task: add small pure-function unit tests with a linked issue; do not touch restricted areas.
4. Documented CI gap: `run-tests.yaml` install steps check `steps.cache-root.outputs.cache-hit` but cache steps have no `id` (observed by a summarizer of the file; verify by reading the file before acting), and `paths: server/**.js` may not match nested files. Source: https://raw.githubusercontent.com/Mintplex-Labs/anything-llm/master/.github/workflows/run-tests.yaml. Marked UNVERIFIED until the raw file is read line by line; CI files require maintainer approval via an issue.
5. Silent fallback: unknown `EMBEDDING_ENGINE` falls back to NativeEmbedder with no error, while unknown `VECTOR_DB` logs an error. Source: https://raw.githubusercontent.com/Mintplex-Labs/anything-llm/master/server/utils/helpers/index.js. Possible test/log-consistency issue; behavior may be intentional (UNVERIFIED), so open an issue first.
6. Open issue #7226 "[FEAT]: add field to specify reasoning efforts for LLMs" and others are feature requests: need maintainer approval before code (https://github.com/Mintplex-Labs/anything-llm/issues/7226). Do not start.

## Good task examples
- Add a focused jest test for an existing helper (style: `server/__tests__/utils/helpers/tiktoken.test.js`, describe/it/expect, real code, no unrelated mocks).
- Fix a labeled bug with a reproduction, a minimal change, and a regression test; PR title `fix: ...`.
- Translation sync fixes in `frontend/src/locales` verified by `yarn translations:verify` (no issue required for translations per CONTRIBUTING.md).

## Changes to reject
- Feature PRs without maintainer approval; PRs without a linked issue (CONTRIBUTING.md).
- New dedicated provider for an OpenAI-compatible service (CONTRIBUTING.md).
- Anything touching custom-role permissions (CONTRIBUTING.md) or areas in RESTRICTED_AREAS.md.
- Auto-generated tests of unrelated functionality; mass formatting/rewrite PRs spanning multiple problems (one problem per PR).
- Issues labeled `core-team-only`, e.g. #7272 (https://github.com/Mintplex-Labs/anything-llm/issues/7272).
- Commits carrying autonomous-agent signatures (CONTRIBUTING.md); resolve with the human owner first.

## UNVERIFIED
- Any claim that specific files contain TODO/FIXME beyond item 1.
- Whether "good first issue" issues are open now: the API query returned an empty list at fetch time (https://api.github.com/repos/Mintplex-Labs/anything-llm/issues?labels=good%20first%20issue&state=open&per_page=10).
- Current status of issues listed (fetched 2026-11; may have changed).


## Verified against a real clone (2026-11-22, `master` @ 472b1e3)
TODO/FIXME markers in the Janitor-allowed paths (`server/utils/helpers`, `server/endpoints`, `collector/utils`, `frontend/src/utils`) were enumerated with grep. None is a good autonomous task:
| Marker | Why it is rejected |
|---|---|
| `server/utils/helpers/chat/responses.js:40` "TODO: update" (API version parameter) | needs knowledge of the external API version; risk of behaviour change |
| `server/endpoints/api/openai/index.js:321` "inputs key support will eventually be removed" | public API contract |
| `server/endpoints/system.js:1094` duplicated endpoint | refactor of an endpoint contract; system endpoints are restricted |
| `server/endpoints/agentFlows.js:112` commented-out "Implement flow execution" | feature work |
| `collector/utils/constants.js:8,59` "Create asDoc.js" | new feature (new parser) |
| `collector/utils/runtimeSettings/index.js:14` | design note, not a bug |
| `frontend/src/utils/paths.js:246` migrate docs links | needs the new URLs; not derivable from the code |
Therefore the first integration-test task is a **configured task**, not a TODO: add `server/__tests__/utils/helpers/numbers.test.js` for `toNonNegativeNumber` (pure function, 15 lines, no existing test; run with `npx jest --findRelatedTests <file>`). Example of a good task description is in `config/repositories.example.yaml` (`tasks:` section).
