# Onyx - Task Playbook

Only evidence-backed opportunities inside verified Community paths. Evidence is thin: my attempts to enumerate TODO/FIXME comments failed (code search and some file reads were rate-limited or blocked). Do NOT invent others.

## Evidence-backed opportunities
1. Missing Google Chat connector. Issue #518 "Support for Google Chat", labels: enhancement, good first issue, maintainer approved. URL: https://github.com/onyx-dot-app/onyx/issues/518 (found via https://api.github.com/search/issues?q=repo:onyx-dot-app/onyx+label:%22good+first+issue%22+state:open). The connector listing has gmail and google_drive but no google_chat directory (https://api.github.com/repos/onyx-dot-app/onyx/contents/backend/onyx/connectors). Path: `backend/onyx/connectors/` (new dir). Caveat: a full connector also needs edits to `backend/onyx/configs/constants.py`, `factory.py`, and `web/src/lib/*`; the first and last are outside verified globs, so this requires explicit coordinator clearance and needs real credentials for tests. Not auto-eligible.
2. Documented process gap: connector docs. The connectors README says new connectors need a setup page in documentation (https://raw.githubusercontent.com/onyx-dot-app/onyx/main/backend/onyx/connectors/README.md). Whether specific connector docs pages are missing under `documentation/` is UNVERIFIED (not checked).
3. Oxlint / type-coverage baselines: web/AGENTS.md says files should be removed from baselines when clean (https://raw.githubusercontent.com/onyx-dot-app/onyx/main/web/AGENTS.md). Baseline files are `.oxlintrc.json` and `web/.type-coverage-baseline.yaml`, which are not verified paths, so only the source-file part is doable; no specific file was identified. UNVERIFIED.

## Seen but NOT usable
- pyproject.toml notes about 63 C901-exempt files "tracked in issue #2403" and S113/B904 cleanup (~460 violations each): https://raw.githubusercontent.com/onyx-dot-app/onyx/main/pyproject.toml . The pyproject is restricted, and issue #2403 at https://github.com/onyx-dot-app/onyx/issues/2403 is actually titled about a Slack "No message timestamp" error, so the reference does not match. Do not use.
- TODO in `.github/workflows/pr-ee-ownership-check.yml`: in `.github` (restricted).

## Good task examples
- Fix a bug confined to one connector folder with a unit test under `backend/tests/unit`.
- Correct an inaccurate page in `documentation/` and run the doc formatter.
- Replace a banned raw element in a `web/src/sections` file the way web/AGENTS.md prescribes.
Each must trace to an approved issue first (CONTRIBUTING.md).

## Changes to reject
- Anything touching `ee` paths or LICENSE files.
- Migrations, auth, DB layer, CI workflows, dependency bumps, lockfiles.
- New async code, raw Redis, `HTTPException`, `assert` in app code, `dataclasses.dataclass` (backend/AGENTS.md).
- Adding files to lint baselines; sleeps/skips in tests.
- PRs over 500 lines of real change.
- Changes that need secrets, live services, or real credentials to verify.

## UNVERIFIED
- Any real TODO/FIXME in Community code (none confirmed; searches blocked).
- Current list of open good-first-issue items beyond #518 (the API returned a single result).
