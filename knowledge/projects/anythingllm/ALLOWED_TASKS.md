# AnythingLLM - Allowed Tasks (derived from read evidence)

These are task classes consistent with the contribution rules. Every task still needs a linked issue and passing lint/tests (https://raw.githubusercontent.com/Mintplex-Labs/anything-llm/master/CONTRIBUTING.md).

## Generally allowed
1. Small, single-problem bug fixes with a linked issue, plus a unit test that exercises the fix (CONTRIBUTING.md: bug fix needs a linked issue; tests required).
2. Adding unit tests for existing pure helpers (server tests live under `server/__tests__`, jest from root; https://api.github.com/repos/Mintplex-Labs/anything-llm/contents/server/__tests__ and https://raw.githubusercontent.com/Mintplex-Labs/anything-llm/master/jest.config.cjs). Tests must test real code, not unrelated behavior.
3. Lint cleanups that `yarn lint:check` reports within server/, frontend/ or collector/ (https://raw.githubusercontent.com/Mintplex-Labs/anything-llm/master/package.json), kept to one concern per PR, only if an issue is linked.
4. Translation work in `frontend/src/locales` (translation PRs are exempt from the issue requirement; CI verifies via `node verifyTranslations.mjs`; CONTRIBUTING.md and https://raw.githubusercontent.com/Mintplex-Labs/anything-llm/master/.github/workflows/check-translations.yaml).
5. Documentation fixes within the repo, using `docs:` PR title (CONTRIBUTING.md). Public API doc changes belong in the `anythingllm-docs` repo (CONTRIBUTING.md).
6. Reproduction/triage comments on open bug issues (CONTRIBUTING.md encourages commenting and asking questions in issues).

## Conditional
- New features: only after explicit maintainer approval on the issue (CONTRIBUTING.md).
- New LLM provider/integration: only after maintainer vetting rules are met (CONTRIBUTING.md).

## Not allowed by default
- See RESTRICTED_AREAS.md and the "reject" list in TASK_PLAYBOOK.md.

## UNVERIFIED
- Which directories maintainers consider "safe" for first-time contributors beyond the above: not stated in sources read.
- Whether frontend lint cleanups are welcomed as standalone PRs: not stated.
