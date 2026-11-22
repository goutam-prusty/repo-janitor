# Onyx - Allowed Tasks

Scope: only paths in VERIFIED_COMMUNITY_PATH_GLOBS (see RESTRICTED_AREAS.md). Anything else is out of scope.

## Allowed (derived from documented contribution paths)
1. Connector fixes and additions under `backend/onyx/connectors/**`, following https://raw.githubusercontent.com/onyx-dot-app/onyx/main/backend/onyx/connectors/README.md. Caveat: adding a connector also edits `backend/onyx/configs/constants.py` and `web/src/lib/*`, which are not verified paths, so a full new connector is NOT allowed unless those are separately cleared. Fixes inside a single connector directory are allowed.
2. Unit tests under `backend/tests/unit/**` (not `unit/ee`). Source: https://raw.githubusercontent.com/onyx-dot-app/onyx/main/backend/tests/README.md
3. Documentation fixes under `documentation/**`, following https://raw.githubusercontent.com/onyx-dot-app/onyx/main/documentation/AGENTS.md (run `python3 scripts/format_docs.py --write`; do not commit logos/icons/openapi.json; docs fix for current release also goes to its `release/vX.Y` branch).
4. Frontend component cleanups in `web/src/refresh-components/**`, `web/src/sections/**`, `web/src/layouts/**` that follow https://raw.githubusercontent.com/onyx-dot-app/onyx/main/web/AGENTS.md (e.g. migrating a touched file to Opal rules, removing it from an oxlint baseline when clean). Never add files to baselines.

## Conditions for every task
- A maintainer-approved issue should exist first (CONTRIBUTING.md: https://raw.githubusercontent.com/onyx-dot-app/onyx/main/CONTRIBUTING.md).
- Max 500 lines of real change per PR.
- Run the allowlisted commands in COMMANDS.md only.
- Follow strict typing, no new async code, TODOs with owner or issue number.
- Regression tests must fail without the fix.

## Not allowed
- Anything in RESTRICTED_PATH_GLOBS.
- Tasks needing live services, secrets, or LLM keys (AGENTS.md says ask the user; do not skip tests).
- Adding sleeps/skips/retries to flaky tests.

## UNVERIFIED
- Whether a given connector directory has nested ee content.
- Which issues carry current maintainer approval (only #518 seen; see TASK_PLAYBOOK.md).
