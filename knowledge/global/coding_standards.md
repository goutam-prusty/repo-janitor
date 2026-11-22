# Coding Standards (global)

- Match the surrounding code style, naming, imports and formatting exactly.
- Change as few lines as possible; do not reformat untouched code.
- Add type annotations or docstrings only where they accompany a real fix or are the task.
- Error handling: raise or return the error type the surrounding code already uses; do not
  swallow exceptions silently; log using the project's existing logger.
- Tests: use the project's existing test framework, fixtures and naming. A regression test
  must fail without the fix and pass with it. Tests must not need network or external services
  unless the project's allowlist says so.
- Preserve license headers and notices in every file you edit.
- No new dependencies, no generated lockfile changes.
- No comments whose only purpose is to make a diff exist.
