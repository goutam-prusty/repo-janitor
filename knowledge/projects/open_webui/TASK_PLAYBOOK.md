AUTONOMOUS MODIFICATION DISABLED: license/branding conditions pending review.

# Open WebUI - Task Playbook

Scope: only evidence-backed opportunities. Nothing here may be executed against upstream without human clearance; any patch is a local draft for human review.

## Evidence-backed opportunities
1. Localization-only changes. The contributing page names i18n as the one category of PR accepted without a prior maintainer request: register the language in `src/lib/i18n/locales/languages.json`, run `npm run i18n:parse`, translate strings; the PR must say it is localization-only (https://docs.openwebui.com/contributing/, https://raw.githubusercontent.com/open-webui/open-webui/main/package.json). Caveat: do not translate or alter the "Open WebUI" product name (see RESTRICTED_AREAS.md).
2. Keep i18n keys in sync. CI runs `npm run i18n:parse` then `git diff --exit-code`, so stale locale files fail the build (https://raw.githubusercontent.com/open-webui/open-webui/main/.github/workflows/frontend.yaml).
3. Reproduction write-up for a maintainer-requested bug: setup, steps, expected vs observed (https://docs.openwebui.com/contributing/). Requires a human to supply the issue URL.
4. Documented gap: no documented backend test command and CI runs no pytest; adding tests requires an explicit maintainer request, so this is a suggestion to raise to a human, not a task (pyproject.toml has pytest-asyncio but no pytest config: https://raw.githubusercontent.com/open-webui/open-webui/main/pyproject.toml, https://docs.openwebui.com/contributing/).

No real TODO/FIXME comments or specific issue URLs were verified (GitHub code search and tree pages were blocked by robots/rate limits). Do not invent any.

## Good task examples (after human clearance)
- "Add a translation for language X, localization-only" following the steps in item 1; verify with `npm run i18n:parse` and a clean `git diff` limited to locale files.
- "Reproduce issue <URL supplied by human> and write up steps and observed behavior" with no code change.
- "Report which CI checks (format, i18n, check, vitest) pass on this checkout" using only the allowlist in COMMANDS.md.

## Changes to reject
- Anything altering "Open WebUI" name, logos, titles, footers or identifiers (LICENSE clause 4: https://raw.githubusercontent.com/open-webui/open-webui/main/LICENSE).
- Edits to LICENSE, LICENSE_HISTORY, LICENSE_NOTICE, CLA, copyright headers.
- Dependency bumps or lockfile regeneration (pins carry "do not update" comments; CI lock-check) (pyproject.toml, backend.yaml URLs).
- Edits to `.github/`, Docker files, migrations, auth, secrets, public API routes (see RESTRICTED_AREAS.md).
- Unsolicited code PRs, issues or comments upstream; they are generally closed without review (https://docs.openwebui.com/contributing/).
- Large refactors, drive-by formatting, fragmented commits, or removing/weakening tests (same URL).
- Working from Python 3.13 or untested Node versions (development page).

## Process when cleared
1. Branch from `dev`; keep the change minimal (https://docs.openwebui.com/contributing/).
2. Run relevant allowlisted checks; report failures verbatim.
3. A human completes the CLA, PR template and maintainer-request link.

## UNVERIFIED
- Any open issue suited to an agent, and any in-code TODO/FIXME.
- Whether the 50-user branding exemption applies to the human operator.
- Current content of the PR template and issue labels.
