# Dify - Allowed Tasks

> **AUTONOMOUS MODIFICATION DISABLED: custom license requires compliance review.**

This stays disabled until the user completes the license review. Nothing below authorizes edits, commits, PRs or running commands until then. Basis: Dify uses a modified Apache 2.0 "Dify Open Source License" with additional conditions on multi-tenant use, frontend logo/copyright, and a contributor agreement (https://raw.githubusercontent.com/langgenius/dify/main/LICENSE).

## While disabled (allowed)
- Read-only research of public files and documentation.
- Updating this knowledge base.
- Drafting proposals as text for the user, not applied to any repo.

## While disabled (not allowed)
- Modifying files in any Dify checkout, opening PRs or issues, pushing, commenting upstream.
- Running any command from COMMANDS.md that modifies files or needs services.

## Candidate tasks after review (conditional, not active)
Each is only a candidate if the user lifts the ban; scope must remain minimal and the PR must link an issue (https://raw.githubusercontent.com/langgenius/dify/main/CONTRIBUTING.md).
- Tasks tied to open `good first issue` items listed in TASK_PLAYBOOK.md.
- Typo or docs fixes (the PR template exempts typo fixes from prior discussion) (https://raw.githubusercontent.com/langgenius/dify/main/.github/pull_request_template.md).
- Adding or updating unit tests where regression risk is meaningful (CONTRIBUTING.md); backend tests in `api/tests/unit_tests`, frontend per `web/docs/test.md` (see TESTING_GUIDE.md).

## Review gates for the user
1. Confirm the multi-tenant condition does not apply to intended use (LICENSE 1(a)).
2. Confirm no change touches frontend logo or copyright information (LICENSE 1(b)).
3. Accept contributor terms in LICENSE section 2 for any upstream contribution.
4. Confirm RESTRICTED_AREAS.md boundaries.

## UNVERIFIED
- Legal interpretation of the license conditions; this file is not legal advice.
