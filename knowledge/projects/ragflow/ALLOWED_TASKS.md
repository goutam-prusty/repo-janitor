# RAGFlow - Allowed Tasks

Principle: the codebase is large and mid-migration. Only take well-isolated tasks that can be verified without running the full stack. Every task must be small (a few files) and pass the narrowest check. Rationale for caution: AGENTS.md says keep changes small and local (https://raw.githubusercontent.com/infiniflow/ragflow/main/AGENTS.md).

## Preferred (low risk)
1. Documentation fixes under `docs/` and READMEs: typos, broken links, command snippets that disagree with the verified docs (e.g. launch doc vs `AGENTS.md` dependency-downloader paths). Docs-only changes do not trigger the main CI (sep-tests.yml path exclusions: https://raw.githubusercontent.com/infiniflow/ragflow/main/.github/workflows/sep-tests.yml).
2. Frontend pure-function tests: add Jest tests for pure utilities in `web/src/utils/` or helper files, placed in `__tests__/` (https://raw.githubusercontent.com/infiniflow/ragflow/main/web/AGENTS.md). Verify with `npm run test` scoped to the file, `npm run lint`, `npm run type-check`.
3. Go unit tests for isolated, pure packages (no services, no CGO needed ideally), named `*_test.go`, no build tag, run via `bash build.sh --test <pkg>` (AGENTS.md). Prefer packages like `internal/utility` after reading them; confirm they do not need native libs first.
4. Small validation fixes with a regression test, where a bug is demonstrable with a unit test and no external service (for example argument parsing in `cmd/args_test.go`-style tests, or SDK client argument handling).
5. Python SDK (`sdk/python/ragflow_sdk`): input-validation fixes or type/doc-string corrections, with tests that mock HTTP (SDK is a `requests` client: https://raw.githubusercontent.com/infiniflow/ragflow/main/sdk/python/pyproject.toml). Note the SDK is marked legacy in AGENTS.md, so check upstream intent before investing.
6. Lint/format-only cleanups limited to files you touch, using the repo's own tools (ruff, gofmt, oxfmt).
7. Tooling scripts tests, e.g. `test/test_check_files.py` style tests for `tools/hooks/check_files.py` (listed in https://api.github.com/repos/infiniflow/ragflow/contents/test).

## Conditions for any task
- Verify the exact command from COMMANDS.md passes before and after.
- Keep license headers unchanged.
- No new dependencies, no lockfile changes (`uv.lock`, `go.sum`, `package-lock`) unless the task is exactly that.
- Follow the repo rule to delete rather than shim legacy code only when the task explicitly asks; otherwise do not remove code.
- One concern per PR; PR must be non-draft with `ci` label to run main CI, which a maintainer applies (CI file above).

## Not suitable even if small
See RESTRICTED_AREAS.md.
