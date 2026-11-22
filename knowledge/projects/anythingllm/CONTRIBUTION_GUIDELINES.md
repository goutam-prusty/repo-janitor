# AnythingLLM - Contribution Guidelines (paraphrased)

Default branch: `master`. Primary source: https://raw.githubusercontent.com/Mintplex-Labs/anything-llm/master/CONTRIBUTING.md (unless another URL is given).

## Issues
- Bugs/feature requests go to the GitHub issue tracker; "good first issue" is recommended for starters.
- Comment on an issue before starting so maintainers can avoid duplicate work.
- Security concerns must not be public issues: report via Huntr or team@mintplexlabs.com.

## Pull request requirements
- Every PR needs a linked issue; translation PRs are the only exception.
- Bug fixes: a linked issue is enough.
- New features: a maintainer must approve the feature on the issue before any code is written. Saying "I'm working on this" does not count; unapproved feature PRs are closed without review.
- Mark work in progress as draft; open PRs are treated as ready for review.
- One problem per PR; self-review first.
- Public API changes require doc updates in the separate `anythingllm-docs` repo.
- PR titles use conventional commit format (e.g. `feat: ...`, `fix: ...`, `docs: ...`).
- Contributions are MIT licensed.

## PR template checklist (https://raw.githubusercontent.com/Mintplex-Labs/anything-llm/master/pull_request_template.md)
- Pick a type: feat, fix, refactor, style, chore, docs.
- Link issues with `resolves #` or `connect #`.
- Fill Description, Visuals (UI changes), Additional Information.
- Developer validations: ran `yarn lint` and committed results, updated docs, tested functionality, verified Docker build succeeds locally.

## Testing expectations
- Unit-test every bug fix and new feature; code without tests is not merged.
- Test error cases; error messages must be understandable.
- Tests must really exercise the change; auto-generated tests on unrelated behavior get the PR closed.

## Rejected or closed (as stated)
- PRs with no linked issue (except translations); feature PRs without prior approval.
- Changes to the permission system for custom roles (fork instead).
- PRs opened by/for a provider mainly for visibility or backlinks.
- LLM-generated tests that do not test the contributed code.
- Commit histories containing autonomous agent signatures such as "Claude Code". NOTE for this janitor: do not add agent signatures to commits in this upstream repo unless the human maintainer of our workflow decides otherwise; flag the conflict with CONTRIBUTING.md first.

## Integrations (maintainer discretion)
- LLM providers that are OpenAI-compatible are rejected in favor of the generic OpenAI Compatible / Generic API connectors. A dedicated one needs custom auth, proprietary SDK/payload, or unique native features, plus market viability (20+ +1 reactions on the issue, verifiable footprint, or stable public API for 90+ days).
- Other third-party integrations need existing traction/relationship and a free tier or trial so maintainers can test.

## AI assistance
- Allowed, but contributor must review, understand and commit the work; low-effort unscrutinized AI output is grounds for closing.

## Setup (fork flow)
`git clone https://github.com/<username>/anything-llm.git`, `git remote add upstream https://github.com/mintplex-labs/anything-llm.git`, `git fetch upstream`, then `yarn setup` and `yarn dev` (CONTRIBUTING.md).

## Lint/format in CI
- PRs touching server/, collector/ or frontend/src/ run `yarn lint:check` per package (https://raw.githubusercontent.com/Mintplex-Labs/anything-llm/master/.github/workflows/lint.yaml).
- PRs touching `frontend/src/locales/*.js` run `node verifyTranslations.mjs` (https://raw.githubusercontent.com/Mintplex-Labs/anything-llm/master/.github/workflows/check-translations.yaml).

## UNVERIFIED
- Branch naming convention: CONTRIBUTING.md does not specify one (stated in the fetched summary).
- Separate commit message rules beyond PR titles: not specified.
- CODEOWNERS / issue templates: not read.
