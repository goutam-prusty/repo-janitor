# Security

## Threat model
Repo Janitor edits repositories on your machine and pushes to your GitHub forks using content produced by an LLM. The LLM output and every repository file are treated as **untrusted input**. The goals: (1) no credential exposure, (2) no access outside five allowlisted forks, (3) no destructive git operations, (4) no code execution chosen by the LLM, (5) no silent expansion of the agent's own permissions.

## Controls and where they live
| Risk | Control | Code |
|---|---|---|
| Acting on the wrong repo | Allowlist of ≤5 repos; fork ≠ upstream enforced in config | `config.py`, `repository_manager.py` |
| Pushing to the wrong remote | `origin` raw URL must equal configured fork (ignoring `insteadOf`); `pushurl` and `upstream` verified; checked on validate, commit and push | `git_manager.verify_remotes` |
| Pushing to upstream / default branch / force / delete | Explicit refspec to `refs/heads/repo-janitor/*` only, no `+`, no delete, no default branch | `git_manager.push_branch` |
| Overwriting human work | Dirty tree (incl. untracked) stops the run; rollback restores only files the agent touched | `repository_manager`, `patch_manager.rollback` |
| Path traversal / symlinks | Normalised relative POSIX paths only; `..`, absolute, drive, `~`, NUL rejected; symlinks anywhere in path rejected | `paths.py` |
| Touching sensitive files | Permanent deny list (`.github`, licences, lockfiles, Docker, migrations, env/keys, `.git`) + per-repo `restricted_paths` + knowledge `RESTRICTED_PATH_GLOBS`; restricted always wins | `paths.py`, `knowledge_loader.py` |
| Arbitrary commands | LLM names allowlisted IDs only; argv, `shell=False`, shell interpreters refused, cwd confined, timeout, scrubbed env | `command_runner.py`, `config.py` |
| Secrets to the LLM | Prompt and context scanned; files like `.env`/keys never read; abort on hit | `secret_scanner.py`, `llm_client.py`, `runner.py` |
| Secrets in commits | Added diff lines scanned; abort and roll back | `validator.py` |
| Secrets in logs | Known env secrets and patterns redacted | `logger.py` |
| Paid / runaway API use | Daily and per-run request budgets, no model switching, quota exhaustion stops the day | `llm_client.py` |
| Multi-provider routing (optional, off by default) | Only explicitly listed providers; strict config validation (unique ids, env-var NAMES, https for non-local endpoints, no credentials in YAML or URLs, key variable not shared across endpoints); fallback only for 5xx/unavailability and temporary rate limits, never for 401/403, billing, hard quota, bad requests, secret/size failures, invalid responses or global budgets; every attempt, failed ones included, counts against the shared budgets; bounded attempts and sleeps; per-provider state holds only ids, flags and timestamps | `config.py`, `llm_router.py`, `llm_client.py` |
| Independent reviewer (optional, off by default) | Different provider family or the review is skipped with a reason; no tools, no environment or config in the prompt; secret/size gate; output parsed as bounded, redacted data; advisory only and never consulted before tests and security checks; same global budgets | `reviewer.py`, `runner.py` |
| Meaningless commits | No-op, whitespace-only, comment-only, version-only rejected; size limits | `patch_manager.py`, `validator.py` |
| Weakening security | Mandatory switches cannot be false; agent never writes `config/` or `knowledge/` | `config.validate` |
| Fake authorship | Automation identity by default, `Automated-by` trailer, human identity only for changes you approved and only if enabled; no history rewriting | `runner.py` |
| Runaway behaviour | Emergency stop file; automatic stop on any security failure; run lock prevents overlap | `state.py`, `runner.py` |

## Residual risks (be aware)
* The LLM can propose a *plausible but wrong* change. Tests are the safety net; use assisted mode first.
* Tests run project code on your machine (`npm`, `uv`, `pytest`): a malicious fork/upstream change could run code. Only enable repositories you trust and keep their dependencies up to date. Child processes get a scrubbed environment, but they run with your user's file permissions.
* Git itself uses your credentials (credential manager / ssh agent) for pushes. Limit that token to the five forks with Contents read/write only.
* The secret scanner is pattern based; it cannot catch every secret.
* Free LLM tiers may retain prompts (see README). With routing or a reviewer enabled, the same prompt content may go to more than one vendor: enable only providers whose terms you accept. Free eligibility of a specific model on your account must be verified by you; Repo Janitor never assumes it.
* Classifying a 429 as "temporary" or "hard quota" relies on provider response text and headers, which vary and can change. The classifier fails closed: a 429 is temporary only with an explicit retryable signal and no billing/payment/credit/quota signal; ambiguous or mixed responses never fall back. Verify it against the providers you enable.
* `github.verify_fork_via_api` is optional and read-only.

## Reporting
This is a personal project. Open a private issue on the repository for vulnerabilities.
