# Open WebUI - Contribution Guidelines (as documented)

## Gate: maintainer request
- Code PRs require an explicit maintainer request. Exception: i18n/localization-only changes. Unsolicited PRs are generally closed without review (https://docs.openwebui.com/contributing/).
- Opening an issue or discussion is not an invitation to submit code (https://raw.githubusercontent.com/open-webui/open-webui/main/CODE_OF_CONDUCT.md).
- Consequence for the agent: do not open upstream PRs autonomously. Any change should be prepared as a local patch/draft for human review only.

## PR mechanics
- Target branch: `dev` (https://docs.openwebui.com/contributing/). Dev setup also says `git checkout dev` (https://docs.openwebui.com/getting-started/advanced-topics/development).
- Use the pull request template; complete the CLA; link the maintainer's request in the "Maintainer Request" section (https://docs.openwebui.com/contributing/).
- Follow existing patterns, stay in agreed scope, no unrelated changes (same URL).
- i18n PRs must state they are localization-only (same URL).
- Reviews are slowed by fragmented commits, unrebased branches and unrelated edits (same URL).
- Commit message convention: not specified on the page (same URL).

## Testing expectations
- New/rewritten automated tests (fixtures, snapshots, infra) also need an explicit request (https://docs.openwebui.com/contributing/).
- Provide reproducible evidence from the running app: setup, steps, expected vs observed before/after (same URL).
- Run relevant existing checks, report failures; never remove, disable or weaken tests (same URL).

## UI changes
- Accessibility: semantic HTML, keyboard navigation, ARIA labels, contrast, alt text; verify with Lighthouse or similar (https://docs.openwebui.com/contributing/).

## Legal
- Contributions fall under the CLA: perpetual, irrevocable, worldwide copyright+patent grant to Open WebUI Inc., incl. sublicensing; contributor represents original work and authority (https://raw.githubusercontent.com/open-webui/open-webui/main/CONTRIBUTOR_LICENSE_AGREEMENT).
- LICENSE says contributing implies agreement to the CLA (https://raw.githubusercontent.com/open-webui/open-webui/main/LICENSE).
- An automated agent cannot meaningfully accept a CLA; a human must.

## Conduct
- Code of Conduct adapted from Contributor Covenant 2.0; zero-tolerance enforcement; report to hello@openwebui.com; security via private reporting (https://raw.githubusercontent.com/open-webui/open-webui/main/CODE_OF_CONDUCT.md).
- Security issues: GitHub security advisories only (https://github.com/open-webui/open-webui).
- Support: issues/discussions, Discord, Reddit (same URL).

## UNVERIFIED
- Exact text of `.github/pull_request_template.md` (fetch blocked by rate limit).
- Issue templates and labels.
- Whether a CONTRIBUTING.md exists (not seen in root listing; none observed).
- Commit message style in practice.
