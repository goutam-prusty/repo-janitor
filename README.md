# Repo Janitor

A small, local, security-first agent that makes **genuine, small maintenance changes** to your own forks of open-source projects.
It runs only on your computer, calls a hosted LLM API for the thinking, and uses a project-specific knowledge base to know what it may and may not touch.

> Repo Janitor is **not** a commit generator. If there is no valid task, it skips the run. It never pads activity.

## How it works

```
 scheduler (Mon-Fri window, jitter)            python -m app.main --run-once / --dry-run
              │                                              │
              └───────────────► Runner ◄─────────────────────┘
                                  │
   1 pick repo (fair rotation) ── 2 validate: path, origin==your fork, upstream, branch, CLEAN tree
   3 load global rules + that project's knowledge only ── 4 pick ONE task (configured, or TODO/FIXME in allowed paths)
   5 gather minimal context (allowed files, secret-scanned) ── 6 LLM → structured JSON proposal
   7 validate: schema, path policy, limits, commit message, tests are allowlisted IDs, no secrets
   8 apply patch (search/replace, exact-once) ── 9 run allowlisted tests (no shell, scrubbed env)
  10 diff checks: size, not a no-op/whitespace/comment-only/version-only, secret scan, no stray files
  11 mode gate:  dry_run → show diff, undo   assisted → you approve   autonomous → automatic
  12 commit on repo-janitor/<date>-<slug> (automation identity) ── 13 push to YOUR FORK branch only ── 14 log
```

Everything the LLM can influence goes through step 7-10. The LLM never sees credentials, never runs commands, and never chooses what to execute (it can only name test-command **IDs** that you allowlisted).

## Features

* Exactly the repositories you list (max 5), each pinned to an expected **fork** and **upstream**; `origin` is verified before every commit and push.
* Three modes: **dry_run** (default), **assisted** (you approve each diff), **autonomous**.
* Per-project knowledge bases (`knowledge/projects/*`) plus global rules; only the relevant ones are sent to the LLM.
* Limits (configurable): 3 files, 50 changed lines, 1 task per run, daily task limit, LLM request budgets.
* Provider-independent LLM client: Google Gemini (official SDK) or any OpenAI-compatible endpoint. By default there is no fallback to another model and never a silent paid model. Optional, explicitly configured multi-provider fallback and an independent read-only reviewer are available (both off by default, see below).
* Mon-Fri scheduler with an 8-hour window, randomised start (seeded per day, stable across restarts), jittered interval, no overlapping runs, safe after reboot.
* Emergency stop, rotating log, JSONL run history, `--summary`.
* No web UI, no database server, no agent framework. Plain Python + git.

## Supported LLM providers and privacy

| Provider | Setting | Notes |
|---|---|---|
| Google Gemini | `provider: gemini`, `api_key_env: GEMINI_API_KEY` | Official `google-genai` SDK. **You must set `llm.model`** to a model that is free on your account (model names and free-tier limits change; check Google AI Studio). |
| OpenAI-compatible | `provider: openai_compatible`, `base_url`, `api_key_env` | Any `/chat/completions` endpoint (Groq, OpenRouter, a local server, ...). |

**Privacy.** Whatever is in the prompt (task text, project rules, the few source files needed) is sent to the provider. Free tiers of hosted APIs commonly permit the provider to retain data and use it to improve products, unlike paid tiers; read your provider's *current* terms before enabling this on code you consider sensitive. The projects here are public open source, which lowers the stakes. Repo Janitor never sends API keys, tokens, `.env` files, key files or unrelated files, and aborts if a prompt or a source file contains a secret-like string.

## Optional: multi-provider fallback and independent review

Both features are **disabled by default**; the single-provider `llm:` settings keep working unchanged. They live under `llm.providers`, `llm.routing` and `llm.reviewer` in `settings.yaml` (see `config/settings.example.yaml`; the shipped values are placeholders, never real keys or verified model ids).

**Providers.** You list each provider explicitly: a unique `id`, `provider` (`gemini` or `openai_compatible`), `model`, `base_url` (OpenAI-compatible only; `https` is required except for `localhost` / loopback) and `api_key_env`, the *name* of the environment variable that holds the key. Only listed providers are ever called: no model discovery, no arbitrary endpoints. Gemini always goes through the official SDK.

> **Free eligibility is yours to verify.** A provider offering a free tier does not make a particular model free for your account. Before enabling a provider, check that exact account, model, rate limits and data-retention terms yourself, and re-check them occasionally. Repo Janitor never assumes a model is free, and `allow_paid_models` must stay `false`.

**Fallback policy** (`llm.routing`). The next provider in `routing.order` is tried only for:
* retryable service errors: HTTP 5xx, timeouts, connection failures (`on_service_unavailable`);
* a *temporary* rate limit (`on_temporary_rate_limit`): a 429 whose response **explicitly** identifies a retryable rate limit (for example "rate limit", "too many requests", "retry in ...", or a sane `Retry-After`) and contains no billing, payment, credit, insufficient-quota, paid-quota or daily-quota wording. The provider is put on a persisted cooldown (no sleeping, no retry of that 429). A 429 that cannot be confidently identified this way is treated as non-temporary: no fallback.

It never falls back for HTTP 401/403, billing / paid / daily-quota exhaustion, an invalid model or malformed request, a secret-scan or prompt-size failure, an invalid response, or any global budget limit. If the preferred provider hit a hard quota today, requests stop rather than silently moving to another provider; a quota stop on one provider does not disable the others (for example the reviewer's). Classification fails closed: ambiguous or mixed-signal 429s never fall back.

**Budgets.** There is one daily and one per-run budget for everything: every network attempt counts (retries, fallbacks, generation, review), failed attempts included, and a global limit stops all providers immediately. `attempts_per_provider` (1-5) and `max_total_attempts` (1-20) bound each request; retry pauses are capped at 10 s.

**Independent reviewer** (`llm.reviewer`). After a change has passed validation and tests, one advisory review can be requested from a provider of a **different vendor/endpoint** than the generator. If none is available (not configured, key missing, cooling down, quota reached, budget used up) the review is skipped and the reason is recorded; the generator's provider is never used as a fallback reviewer. The reviewer is a plain text request with no tools: it gets the task, rationale, risks, changed files, test results and diff, never environment variables, keys or config, and the usual secret / size gate applies. Its verdict is shown to you and recorded in the run history (`review`) but cannot override tests, security checks, allowlists or your approval.

## Security model (summary, details in SECURITY.md)

* Repo allowlist; `origin` must be `https://github.com/<you>/<repo>` (or the ssh form) equal to the configured fork; an `upstream` remote, if present, must be the configured canonical project; `pushurl` is checked too.
* Pushes: one new branch under `repo-janitor/`, explicit refspec, never forced, never to the default branch, never to upstream, never delete.
* Dirty working tree → stop. Human changes are never touched.
* Patches cannot touch `.github/`, licences, lockfiles, Docker/deploy files, migrations, env/key files, symlinks, or anything outside `allowed_paths` or inside `restricted_paths` / the knowledge base's `RESTRICTED_PATH_GLOBS`.
* Commands: argv lists from your config, `shell=False`, shell interpreters rejected, environment scrubbed of tokens, hard timeouts.
* Required security switches in `settings.yaml` cannot be set to `false`; the loader refuses to start.
* The agent has no code path that writes to `knowledge/` or `config/`. Only you (or `--update-knowledge`) change them.
* First push to each fork requires `--confirm-push <repo>` typed by you.
* Any security failure sets the emergency stop; clear it with `--resume` once you understand why.

## Repository status (read this before enabling anything)

| Project | Licence (as read from upstream) | Default branch | Status in the template |
|---|---|---|---|
| RAGFlow | Apache-2.0 | `main` | Allowed, narrow paths (docs, frontend utils tests, Python SDK) |
| AnythingLLM | MIT | **`master`** | Allowed, narrow paths. See "Upstream contribution rules" below |
| Onyx | MIT for Community Edition; **Enterprise Edition under directories named `ee`** | `main` | Community paths only (`backend/onyx/connectors`, `backend/tests/unit`, `documentation`); every `ee` path restricted |
| Dify | Custom "Dify Open Source License" (Apache 2.0 + conditions) | `main` | **Disabled** until you set `compliance_review_done: true` |
| Open WebUI | Custom licence requiring preserved branding | `main` | **Disabled** until you set `compliance_review_done: true` |

Dify and Open WebUI refuse to run while their knowledge base carries the `AUTONOMOUS MODIFICATION DISABLED` banner **or** `compliance_review_done` is false. Remove the banner yourself after you have reviewed the licence summary in `PROJECT_OVERVIEW.md` / `RESTRICTED_AREAS.md` (and the upstream LICENSE).

**Upstream contribution rules matter.** AnythingLLM's CONTRIBUTING.md says it requires a linked issue for PRs and rejects commit histories that carry autonomous-agent signatures. Repo Janitor only pushes branches to *your fork*; it never opens PRs. If you later open a PR upstream, follow each project's rules yourself. Commits carry an `Automated-by: repo-janitor` trailer and an automation identity by design (honest attribution). Do not submit agent-authored work upstream where the project forbids it.

## Knowledge bases

```
knowledge/
  global/    agent_rules.md security_rules.md coding_standards.md git_rules.md task_selection_rules.md
  projects/  dify/ open_webui/ ragflow/ anythingllm/ onyx/
             └─ PROJECT_OVERVIEW ARCHITECTURE TECH_STACK CONTRIBUTION_GUIDELINES ALLOWED_TASKS
                RESTRICTED_AREAS TESTING_GUIDE COMMANDS TASK_PLAYBOOK   (.md)
```

They were written by reading the upstream repositories' public files (README, CONTRIBUTING, LICENSE, package/pyproject files, CI workflows, directory listings) on **2026-11-21/22**. Every claim cites its source, and each file has an `UNVERIFIED` section for what could not be read. **They were not produced from a local clone and no listed command was executed**, so treat commands as "documented upstream", and re-check them against your own clone before enabling a repository. Upstream changes; refresh the files periodically.
The prompt gets: the 5 global files + the project's `ALLOWED_TASKS`, `RESTRICTED_AREAS`, `CONTRIBUTION_GUIDELINES`, `TASK_PLAYBOOK`, `TESTING_GUIDE` (size-capped). Update knowledge manually: edit the files, or `python -m app.main --update-knowledge ragflow ALLOWED_TASKS.md my_new_file.md`.

## Installation

Requires Python 3.10+ and git.

```bash
git clone https://github.com/<you>/repo-janitor.git && cd repo-janitor
./scripts/setup_linux.sh        # macOS: ./scripts/setup_macos.sh   Windows: powershell -File scripts\setup_windows.ps1
source .venv/bin/activate       # Windows: .\.venv\Scripts\Activate.ps1
```

The script creates `.venv`, installs pinned dependencies, and copies `config/*.example.yaml` to `config/settings.yaml` / `config/repositories.yaml` and `.env.example` to `.env` (all git-ignored).

### Environment variables (`.env`)
| Variable | Purpose |
|---|---|
| `GEMINI_API_KEY` | LLM key (name configurable via `llm.api_key_env`). Never put it in YAML. |
| `GITHUB_TOKEN` | Optional. Only for `github.verify_fork_via_api`. Pushes use your normal git credentials (credential manager / ssh agent), not this token. |

### GitHub authentication
Create **fork** copies of the projects in your own account, clone those forks, and let git authenticate through the OS credential manager or an SSH key. To limit blast radius, prefer a **fine-grained personal access token** limited to exactly your five forks with only *Contents: read & write* (add *Metadata: read*, automatic), and no workflow/admin/secrets permissions, stored by Git Credential Manager (or use SSH deploy-style keys per fork). A GitHub App installed on only those forks is the strictest option but needs extra setup that Repo Janitor does not require.

### Clone the forks and configure paths
```bash
git clone https://github.com/<you>/ragflow.git ~/code/ragflow
cd ~/code/ragflow && git remote add upstream https://github.com/infiniflow/ragflow.git && cd -
```
Do the same for the others (AnythingLLM's default branch is `master`). In `config/repositories.yaml` set `path`, `fork` (`<you>/<repo>`), and `enabled: true` for one repository at a time. Run `python -m app.main --validate-config`.

## Usage

```bash
python -m app.main --validate-config      # settings, knowledge files, repo checks
python -m app.main --list-repositories
python -m app.main --status
python -m app.main --dry-run              # propose + validate + show diff; commits nothing
python -m app.main --run-once --mode assisted   # you approve each diff
python -m app.main --confirm-push ragflow       # once per fork, before the first push
python -m app.main --run-once --mode autonomous # needs git.automatic_commit/push true
python -m app.main --start-scheduler      # foreground loop; needs scheduler.enabled: true
python -m app.main --stop                 # emergency stop      --resume to clear
python -m app.main --summary | --show-logs | --show-usage
python -m app.main --verify-commands ragflow   # commands/scripts/path globs vs the real clone
python -m app.main --check-llm                 # one tiny real LLM request
python -m app.main --audit-exposure            # secrets / sensitive files in logs and LLM requests
```

Recommended rollout: (1) several dry runs per repo and read the diffs, (2) assisted mode, (3) `--confirm-push`, (4) autonomous only after you trust it. A dry run never consumes a task, so you can repeat it and then run assisted mode on the same task. Assisted mode commits and pushes after your explicit approval (the first push per fork also needs `--confirm-push`) even when `git.automatic_push` is `false`; that setting only governs autonomous mode. Autonomous mode additionally needs `git.automatic_commit: true` and `git.automatic_push: true`; otherwise changes are discarded or stay local.

### Scheduling
`scheduler` settings: working days, `window_start` + random `window_start_jitter_minutes`, `daily_window_hours`, `minimum/maximum_interval_minutes` plus `jitter_minutes`. `--start-scheduler` runs in the foreground (use `tmux`, a systemd user service, launchd, or Task Scheduler "at logon" to keep it alive). It stores its plan in `state/state.json`, so after a reboot it resumes sensibly; while the computer is off nothing runs. Randomness spreads work through the day; it does not hide that the changes are automated.

### Logging
`logs/repo_janitor.log` (rotating, secrets redacted) and `logs/runs.jsonl` (one record per run: repository, task, model, token usage, files, diff stats, tests, commit hash, push status, errors).

## Integration testing (Phase 2)
`docs/PHASE2_INTEGRATION_TEST.md` is the step-by-step procedure for the first real-world test (forks, verification, Gemini ping, dry run, assisted push, stop/budget/restart checks, exposure audit). `docs/PHASE2_REPORT.md` records what was verified in the development sandbox and what still needs your machine. Helper commands: `--verify-commands <repo>`, `--check-llm`, `--audit-exposure`; helper script: `scripts/phase2_scheduler_probe.py`.

## Cost considerations
Each task uses 1-3 LLM requests (default caps: 3 per run, 40 per day, `max_tasks_per_day: 3`). With a free tier this costs nothing; when the quota is exhausted the run stops and waits. `allow_paid_models` must stay `false`; Repo Janitor has no code to switch to a paid model. With optional routing/reviewer enabled, each attempt on any provider, including reviews, uses the same request budgets, so budget for up to one extra request per task for the review.

## Troubleshooting
| Symptom | Fix |
|---|---|
| `llm.model is empty` | Set an explicit free-tier model in `settings.yaml`. |
| `blocked: uncommitted changes` | Commit/stash your own work; the agent never touches it. |
| `blocked: checked out branch ...` | Check out the repo's `default_branch` (AnythingLLM uses `master`). |
| `security: origin is X, expected the authorised fork Y` | Fix the remote or the config. The emergency stop is set; run `--resume` afterwards. |
| `stopped` | Emergency stop is active: `--status`, then `--resume`. |
| `committed locally ... not been confirmed` | Run `--confirm-push <repo>` once. |
| tests "not found" | Install the project's dependencies in your clone; commands in `repositories.yaml` are run as configured. |
| Windows `npm`/`yarn` not found | Make sure they are on `PATH` for the shell that starts Repo Janitor. |

## Limitations
* Task discovery is conservative: configured tasks first, then TODO/FIXME markers in allowed paths. Many runs will end with "no valid task"; that is intended.
* Edits are search/replace on text files (no binary/lockfile/renames/deletes).
* Quality depends on the LLM; all gates are mechanical. Review diffs in assisted mode first.
* Large frameworks (RAGFlow, Dify, Onyx) need their toolchains installed locally for tests; commands that need Docker/databases are intentionally not allowlisted.
* Knowledge bases reflect upstream as read in Nov 2026 and contain UNVERIFIED items.
* Repo Janitor does not open pull requests and does not make anything upstream.

## Development
```bash
pip install -r requirements-dev.txt && python -m pytest
```
See `TEST_REPORT.md` for what is covered.

## Licence
MIT (this tool). The five target projects keep their own licences; none of their source is included here.
