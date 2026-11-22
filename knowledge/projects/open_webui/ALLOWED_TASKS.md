# Open WebUI - Allowed Tasks

> **AUTONOMOUS MODIFICATION DISABLED: license/branding conditions pending review.**

Until a human clears the license/branding review, the agent is READ-ONLY on this project. The list below is what would be permitted after clearance, and what is permitted now.

## Permitted now (no modification)
- Read files, summarize architecture, and run low-cost, non-modifying commands from COMMANDS.md.
- Draft analysis notes or proposed patches outside the repo tree for human review.
- Triage: reproduce a reported problem locally only if a human supplies the issue link.

## Candidate tasks AFTER human clearance (each still needs a human to open any upstream PR)
Upstream requires an explicit maintainer request for code PRs, with i18n as the exception (https://docs.openwebui.com/contributing/).
1. Localization-only changes: register language in `src/lib/i18n/locales/languages.json`, run `npm run i18n:parse`, translate strings (https://docs.openwebui.com/contributing/).
2. Formatting-only fixes that make CI checks pass: `ruff format` for backend, `npm run format` for frontend (https://raw.githubusercontent.com/open-webui/open-webui/main/.github/workflows/backend.yaml, https://raw.githubusercontent.com/open-webui/open-webui/main/.github/workflows/frontend.yaml). Only if requested.
3. Keeping `i18n:parse` output in sync (CI fails on `git diff --exit-code` after format+parse) (frontend.yaml above).
4. Reproduction write-ups for a maintainer-requested bug, with setup, steps, expected vs observed (https://docs.openwebui.com/contributing/).

## Not permitted (see RESTRICTED_AREAS.md)
- Anything touching branding, license, CLA, auth, secrets, migrations, workflows, Docker/deploy, lockfiles, public API.
- Dependency bumps (several pins carry "do not update" comments in pyproject.toml: https://raw.githubusercontent.com/open-webui/open-webui/main/pyproject.toml).
- Adding, rewriting or removing tests without an explicit request (https://docs.openwebui.com/contributing/).
- Opening unsolicited PRs/issues/comments upstream.

## Task hygiene
- Keep each change minimal and in scope; no unrelated edits (https://docs.openwebui.com/contributing/).
- Branch from `dev` for any prepared patch (same URL).

## UNVERIFIED
- Whether this agent runs against a fork or a local checkout, and whether the 50-user branding exemption could apply (legal call, not for the agent).
