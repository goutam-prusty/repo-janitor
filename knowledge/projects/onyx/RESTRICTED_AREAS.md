# Onyx - Restricted Areas and License Boundary

## License evidence
- Root LICENSE: everything under directories named `ee` is under the Onyx Enterprise License; each ee directory has an identical copy at `backend/ee/LICENSE`, `web/src/app/ee/LICENSE`, `web/src/ee/LICENSE`. Content outside those directories is "MIT Expat". Third-party components keep their own licenses. Source: https://raw.githubusercontent.com/onyx-dot-app/onyx/main/LICENSE
- The three ee LICENSE files (read): Onyx Enterprise License. Production use needs a subscription/valid Enterprise License; modification for development/testing is allowed but DanswerAI keeps ownership of modifications; no copying/distribution/sublicensing beyond that. Sources: https://raw.githubusercontent.com/onyx-dot-app/onyx/main/backend/ee/LICENSE , https://raw.githubusercontent.com/onyx-dot-app/onyx/main/web/src/app/ee/LICENSE , https://raw.githubusercontent.com/onyx-dot-app/onyx/main/web/src/ee/LICENSE
- EE directories confirmed by listing: `backend/ee/` (LICENSE, `__init__.py`, `onyx/`), `web/src/ee/` (LICENSE, hooks, lib, providers, sections, views), `web/src/app/ee/` (LICENSE, admin, agents, layout.tsx, EEFeatureRedirect.tsx, __tests__). Sources: https://api.github.com/repos/onyx-dot-app/onyx/contents/backend/ee , .../web/src/ee , .../web/src/app/ee
- A further `ee` directory exists in tests: `backend/tests/unit/ee` (https://api.github.com/repos/onyx-dot-app/onyx/contents/backend/tests/unit). By the LICENSE wording it is EE.
- CI check `pr-ee-ownership-check.yml` guards only `backend/ee/**`, `web/src/ee/**`, `web/src/app/ee/**` and requires org-member authors. Source: https://raw.githubusercontent.com/onyx-dot-app/onyx/main/.github/workflows/pr-ee-ownership-check.yml
- EE contributions require the IP Assignment Agreement (see CONTRIBUTION_GUIDELINES.md).
- Public FOSS mirror removes `backend/ee` and the two LICENSE files, but keeps `web/src/app/ee` content ("intentionally keeping" comment). That shows the MIT/EE boundary is not simply "removed from mirror". Source: https://raw.githubusercontent.com/onyx-dot-app/onyx/main/backend/scripts/make_foss_repo.sh

## Rules for the agent
- Work ONLY in paths matching VERIFIED_COMMUNITY_PATH_GLOBS and not matching any restricted glob. Restricted wins on conflict.
- If a path contains an `ee` segment or a `LICENSE` file differing from MIT, stop.
- Do not edit `.github/**`, lockfiles, migrations, auth, or billing-like areas: not verified, so restricted by default.
- Verification basis: the LICENSE rule (non-ee = MIT Expat) plus a directory listing that I read showing the directory exists outside an ee tree. Nested `ee` directories deeper than the listings I read cannot be excluded by listing, which is why `**/ee/**` is restricted globally and why the verified list is narrow.

## RESTRICTED_PATH_GLOBS
```
backend/ee/**
web/src/ee/**
web/src/app/ee/**
**/ee/**
**/ee
**/LICENSE
backend/tests/unit/ee/**
backend/onyx/server/features/build/**
backend/alembic/**
backend/alembic_tenants/**
backend/onyx/auth/**
backend/onyx/db/**
backend/requirements/**
backend/generated/**
backend/keys/**
backend/lint/**
backend/scripts/**
backend/model_server/**
backend/shared_configs/**
backend/tests/integration/**
backend/tests/external_dependency_unit/**
backend/Dockerfile*
backend/uv.lock
contributor_ip_assignment/**
.github/**
.agents/**
.claude/**
.codex/**
.vscode/**
deployment/**
mobile/**
web/desktop/**
desktop/**
web/lib/opal/**
web/src/components/**
web/src/i18n/messages/**
documentation/developers/api_reference/openapi.json
pyproject.toml
uv.lock
web/package.json
web/bun.lock
LICENSE
```

## VERIFIED_COMMUNITY_PATH_GLOBS
Verified = outside any ee tree per LICENSE, and the top-level directory listing was read. Still subject to restricted globs above.
```
backend/onyx/connectors/**
backend/tests/unit/**
documentation/**
web/src/refresh-components/**
web/src/sections/**
web/src/layouts/**
```
Sources: LICENSE (URL above); listings https://api.github.com/repos/onyx-dot-app/onyx/contents/backend/onyx/connectors , .../backend/tests/unit , .../documentation , .../web/src.
Note: `backend/tests/unit/ee/**` is carved out by the restricted list. Backend/connector code that touches `backend/onyx/db/**` is restricted. `web/src/refresh-components` and `sections` contents were not listed (only the existence of the dirs), so treat edits there as needing a pre-edit check for ee segments and LICENSE files.

## UNVERIFIED
- Whether any `ee` directories exist inside `backend/onyx/**`, `backend/tests/**` (beyond unit/ee), `web/lib/**`, `desktop/`, `mobile/`, `tools/` (listings failed or were not requested).
- Contents of `backend/ee/onyx` (listing failed).
- Whether `documentation/` has its own license terms (no LICENSE seen in listing; only top-level entries read).
