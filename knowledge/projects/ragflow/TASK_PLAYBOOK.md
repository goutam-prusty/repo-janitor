# RAGFlow - Task Playbook

## Evidence-backed opportunities
No real TODO/FIXME comments, open issues, or bug reports were inspected: GitHub code search and issue pages were not reachable with the available tools (tree pages blocked by robots; fetching hit a rate limit). So no TODO/issue-backed tasks are listed. The agent must find and cite its own before acting (search the checked-out code for TODO/FIXME and link a real issue URL).

Documented gaps and observed items (each with source):
1. Doc inconsistency: AGENTS.md names `uv run ragflow_deps/download_deps.py`, while the launch doc names `uv run deps/download_deps.py` and the README says `deps/download_deps.py` is for dependency images/CI. Root listing shows `deps/` and no `ragflow_deps/` dir. Candidate: a docs fix after a human confirms which is current. Sources: https://raw.githubusercontent.com/infiniflow/ragflow/main/AGENTS.md, https://raw.githubusercontent.com/infiniflow/ragflow/main/docs/develop/launch_ragflow_from_source.md, https://github.com/infiniflow/ragflow
2. Doc inconsistency: launch doc lists Python 3.10+ for downloader tooling while the root pyproject requires `>=3.13,<3.14`. Candidate: clarify only if confirmed. Sources: launch doc, https://raw.githubusercontent.com/infiniflow/ragflow/main/pyproject.toml
3. Possible stale test target: `run_tests.py` points at `test/unit_test`, which does not appear in the `test/` listing; also its coverage targets `common`, which is not a root dir. Candidate: report to a human; do not fix blindly. Sources: https://raw.githubusercontent.com/infiniflow/ragflow/main/run_tests.py, https://api.github.com/repos/infiniflow/ragflow/contents/test
4. Thin test visibility: `sdk/python/tests/` holds a single file, `test_session.py`, versus several `ragflow_sdk/modules/` (modules not listed). Candidate: mock-based unit tests for SDK helpers, subject to the SDK being legacy. Source: https://api.github.com/repos/infiniflow/ragflow/contents/sdk/python/tests
5. test/README.md example uses `RAGFLOW_IMAGE=infiniflow/ragflow:v1.0.0` and notes in the Infinity section `HTTP_API_TEST_LEVEL` is not re-exported (observed by the fetch summary). Candidate: docs clarity fix. Source: https://raw.githubusercontent.com/infiniflow/ragflow/main/test/README.md

All five are leads, not confirmed bugs; verify against the live file before acting.

## Good task descriptions (examples)
- "In docs/develop/launch_ragflow_from_source.md, fix the downloader path so it matches the file that exists in the repo; docs only; link the AGENTS.md line; no CI triggered."
- "Add a Jest test for pure function X in web/src/utils/ under `__tests__/`; run `npm run test -- <file>` and `npx oxfmt --check`."
- "Add a table-driven Go unit test for package Y (no build tag) covering empty input; run `bash build.sh --test ./internal/Y/...`."
- "Fix a typo in a code comment in file Z; no behavior change."

## Changes to reject
- Anything touching restricted areas (RESTRICTED_AREAS.md): ingestion, engines, dao/migrations, docker, CI, build scripts.
- Adding compatibility shims, deprecated branches, or Python fallbacks (conflicts with AGENTS.md).
- Dependency bumps, lockfile churn, mass reformatting, sweeping renames.
- Tests that need real services without the right build tag, or tests placed in a `tests/` dir under `web/`.
- Adding files to `web/src/components/ui/`, hex colors, or inline JSX arrow handlers.
- Removing license headers; PRs bypassing hooks with `--no-verify`.
- Unverifiable "fixes" with no reproduction or test.

## Workflow
1. Read AGENTS.md (and web/AGENTS.md for frontend) in the checkout; 2. pick a task from above; 3. run the narrowest check before and after; 4. one-concern change; 5. open non-draft PR and ask a maintainer for the `ci` label.
