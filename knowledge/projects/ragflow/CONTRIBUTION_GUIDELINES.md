# RAGFlow - Contribution Guidelines

## Important gap
The page https://ragflow.io/docs/dev/contributing returned only front matter (`canonical: /docs/contributing`) with no body text through the fetch tool. Its actual requirements are therefore UNVERIFIED (see bottom). Nothing below is taken from that page. The README says contributions are welcome and tells readers to read that guide first (https://raw.githubusercontent.com/infiniflow/ragflow/main/README.md).

## Verified conventions (from repository files)

### Repo-wide (AGENTS.md, https://raw.githubusercontent.com/infiniflow/ragflow/main/AGENTS.md)
- Keep changes small and local unless the task is an explicit broad refactor.
- Inspect the code path that owns the behavior before editing.
- Run the narrowest relevant test, lint or build after each change.
- Delete legacy/deprecated/compat shims rather than adding them; no dual-track paths; remove dead tests, commented-out code and stale docs; keep comments free of migration history.
- Minimize public surface; make helpers private when possible.
- Verify each review comment against code or tests before acting.
- When taking over a community PR by rewriting history, keep the original author and add the maintainer with a `Co-authored-by:` trailer.
- GORM: never pass a bare string ID to `Take`/`First`; use `Where("id = ?", id)`.
- Shared DB schema: do not rename indexes in migrations; declare shared unique indexes on both Go and Python sides.
- Tests touching real services must carry the matching Go build tag (`integration`, `e2e`, `manual`); `manual` is never in CI.

### Frontend (web/AGENTS.md, https://raw.githubusercontent.com/infiniflow/ragflow/main/web/AGENTS.md)
- Run oxfmt and oxlint on changed files; never use `--no-verify`.
- Tests go in `__tests__/` (never `tests/`) or co-located `foo.test.ts(x)`.
- Do not modify `src/components/ui/` without explicit approval; no hex colors, use tailwind tokens; no inline arrow functions in JSX event props; use query-key factories; i18n keys only in languages requested (sentence case in `en.ts`).
- Frontend targets only the Go backend; no backend-variant code.

### Go naming (https://raw.githubusercontent.com/infiniflow/ragflow/main/.agents/rules/named.md)
See TECH_STACK.md summary.

### CI / PR mechanics (https://raw.githubusercontent.com/infiniflow/ragflow/main/.github/workflows/sep-tests.yml, first 100k chars read)
- The main test workflow runs on PRs only when the PR is non-draft and has the `ci` label; docs/markdown-only changes are excluded from triggers.
- Preflight runs lefthook in check-only mode on changed files plus web checks (oxfmt, oxlint, a check that no changed file sits in a `tests/` dir).
- Go unit tests, Infinity and Elasticsearch integration suites, native backend tests run depending on changed paths.

### Pre-commit (https://raw.githubusercontent.com/infiniflow/ragflow/main/lefthook.yml)
- Jobs: end-of-file, trailing whitespace, mixed line endings, ruff, ruff-format, gofmt, check-yaml/json/case-conflict/merge-conflict/symlinks.

## License (Apache-2.0)
- Repo is Apache-2.0 (https://github.com/infiniflow/ragflow). Agent rule (general Apache practice, not read from a ragflow file): do not remove or alter existing license headers or notices; do not add code copied from incompatible licenses.

## Commit/PR title conventions
- No commit-message or PR-title format was found in the files read. UNVERIFIED. Use plain, descriptive imperative messages and mention only what changed.

## UNVERIFIED
- Body of ragflow.io/docs/dev/contributing (PR flow, issue templates, any CLA/DCO, commit prefixes).
- No CONTRIBUTING.md, PR template or issue templates were checked (the `.github` listing beyond `workflows` was not fetched).
