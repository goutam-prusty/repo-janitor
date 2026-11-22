# Dify - Contribution Guidelines

> **AUTONOMOUS MODIFICATION DISABLED: custom license requires compliance review.**

Source of truth: https://raw.githubusercontent.com/langgenius/dify/main/CONTRIBUTING.md unless another URL is cited.

## Process
- Read the "License and Contributor Agreement" and the code of conduct before contributing (CONTRIBUTING.md).
- Pick a `good first issue` as a starting point (CONTRIBUTING.md).
- PR steps: fork; open an issue to discuss the change before drafting a PR; branch; add or update tests when behavior changes or regression risk is meaningful; make sure existing tests pass; link the issue with `fixes #<issue_number>` (CONTRIBUTING.md).
- New model runtimes or tools belong in the `dify-plugins` repo; updates, tool fixes and bug fixes go to `dify-official-plugins` (CONTRIBUTING.md).
- Security issues are reported privately, never as public issues (CONTRIBUTING.md); channel: GitHub Security Advisories at https://github.com/langgenius/dify/security/advisories/new (https://raw.githubusercontent.com/langgenius/dify/main/SECURITY.md).

## AI-assisted contributions
- Allowed, but the contributor must understand and verify every change and describe problem, solution and test results in their own words. Low-quality or repetitive submissions may be closed (CONTRIBUTING.md).

## PR template (https://raw.githubusercontent.com/langgenius/dify/main/.github/pull_request_template.md)
- Needs an associated issue and a "Fixes #" reference.
- Sections: Summary, Screenshots (before/after), Checklist.
- Checklist: docs update noted; acknowledgement the PR may be closed without prior discussion (typo fixes exempt); change verified with tests where risk justifies; documentation updated; backend lint and type checks run plus frontend staged checks.
- A `semantic-pull-request.yml` workflow exists (name only; contents not read) (https://api.github.com/repos/langgenius/dify/contents/.github/workflows).

## Contributor agreement / license conditions
- No separate CLA signing flow is described in CONTRIBUTING.md. Contribution terms live in LICENSE section 2: contributors agree the producer may make the license stricter or more relaxed, and that contributed code may be used commercially, including in cloud operations (https://raw.githubusercontent.com/langgenius/dify/main/LICENSE).
- Copyright holder named in LICENSE: LangGenius, Inc. (same URL).
- The license is a modified Apache 2.0; multi-tenant operation and removing frontend logo/copyright need authorization (same URL). Details in PROJECT_OVERVIEW.md.

## Repo-specific rules from AGENTS.md files
- Follow the nearest scoped `AGENTS.md`; stay within requested scope (https://raw.githubusercontent.com/langgenius/dify/main/AGENTS.md).
- Backend: read backend architecture docs before changing backend code; config via `configs.dify_config`, storage via `extensions.ext_storage.storage`, outbound HTTP via `core.helper.ssrf_proxy`; new SQLAlchemy models inherit `models.base.TypeBase`; Celery tasks idempotent (https://raw.githubusercontent.com/langgenius/dify/main/api/AGENTS.md).
- Frontend: generated `consoleQuery`/`consoleClient` for backend calls, UI strings in `web/i18n/locales/en-US/` plus all locales, no edits to generated contracts (https://raw.githubusercontent.com/langgenius/dify/main/web/AGENTS.md).
- Docker env: keep `docker/.env.example` to variables needed for default start; optional settings go in `docker/envs/*.env.example` (AGENTS.md).
- CI guards reject new uses of certain patterns (new `getattr`, controller SQLAlchemy, session mocks, spec mocks, BaseModel, cast, constructor bypass, multi-string literals, test doubles) (https://raw.githubusercontent.com/langgenius/dify/main/.github/workflows/style.yml).

## Ownership (CODEOWNERS) (https://raw.githubusercontent.com/langgenius/dify/main/.github/CODEOWNERS)
- Default owners `*`: crazywoola, laipz8200; `/docker/*` laipz8200; `/docs/` crazywoola; migrations have dedicated owners; `/api/` default QuantumGhost; `/web/` default iamjoel. Expect review from these owners.

## UNVERIFIED
- Branch naming and commit message conventions (none read; `semantic-pull-request.yml` suggests semantic PR titles but was not read).
- Whether a CLA bot exists.
- Contents of `.github/instructions/`, `.github/ISSUE_TEMPLATE`, `docs/BACKEND_*` guides, `web/README.md`, `packages/tooling/README.md`.
