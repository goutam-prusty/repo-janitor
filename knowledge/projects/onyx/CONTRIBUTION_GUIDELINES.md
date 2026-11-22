# Onyx - Contribution Guidelines

Primary sources: https://raw.githubusercontent.com/onyx-dot-app/onyx/main/CONTRIBUTING.md , https://raw.githubusercontent.com/onyx-dot-app/onyx/main/AGENTS.md , https://raw.githubusercontent.com/onyx-dot-app/onyx/main/contributing_guides/best_practices.md

## Process
1. Open a GitHub issue and gather upvotes; maintainers review. Approved issues come with team commitments (CONTRIBUTING.md).
2. Design doc / PRD may be requested before coding (CONTRIBUTING.md).
3. Fork-and-PR workflow; all tests must pass and all comments be addressed.
4. PRs of at most 500 lines of real change; merge often; large features go in small increments behind feature flags, removed after rollout; test both flag states (CONTRIBUTING.md, best_practices.md).
- Branch naming and commit message format: not specified in CONTRIBUTING.md.

## Contributor IP assignment (paraphrased)
Source: https://raw.githubusercontent.com/onyx-dot-app/onyx/main/contributor_ip_assignment/EE_Contributor_IP_Assignment_Agreement.md (files: .md and .pdf, listed at https://api.github.com/repos/onyx-dot-app/onyx/contents/contributor_ip_assignment)
- Applies only to contributions to Enterprise Edition parts (any `ee` directory, files marked proprietary, derivatives). MIT-only contributions fall outside it.
- Contributor assigns contribution IP to DanswerAI, Inc., waives asserting moral rights, assigns or broadly licenses patent rights, and agrees to sign further documents (company may sign if they refuse).
- Contributor represents they have authority, own or cleared the rights, no conflicting employer/academic agreement, no GPL/AGPL-type copyleft code without written consent, no third-party confidential info.
- Company has no duty to accept or merge. California law governs.
- CONTRIBUTING.md says EE contributions require signing this. The agent must not touch EE paths, so it should never trigger this.

## Code style highlights
- Strict typing; Pydantic over dataclasses (ruff TID251 bans dataclasses); no `assert` in app code; finite HTTP timeouts; timezone-aware datetimes; fail loudly; no new async code; no commented-out code; TODOs must name an owner or issue number. Sources: CONTRIBUTING.md, backend/AGENTS.md (https://raw.githubusercontent.com/onyx-dot-app/onyx/main/backend/AGENTS.md).
- Raise `OnyxError(OnyxErrorCode.X, ...)` not `HTTPException`; no `response_model` on new routes; no raw Redis; Celery tasks use `@shared_task` and need `expires=` (backend/AGENTS.md).
- Frontend rules (Opal components, no `dark:`, no raw `<button>`, absolute imports, i18n keys in every locale): https://raw.githubusercontent.com/onyx-dot-app/onyx/main/web/AGENTS.md
- Prose (docs, commits, PR text) follows ASD-STE100 Simplified Technical English, sentences of 20 words or fewer (AGENTS.md).
- Update `documentation/` in the same PR when customer-visible behavior changes (AGENTS.md).

## Agent-specific rules (AGENTS.md)
- Regression tests must fail without the fix; do not add sleeps/skips/retries to flaky tests; after three failed fix rounds ask a human.
- Never commit secrets; follow existing RBAC patterns.
- Rebase on origin/main if conflicting or stale (>3 days).

## UNVERIFIED
- PR template and CODEOWNERS (not read).
- CONTRIBUTING.md names maintainers for review contact; not recorded here.
