# Test Report

Executed on Linux, Python 3.13.18, git 2.43.0, with `python -m pytest` (pinned `pytest==9.1.1`).
**Result: 220 passed, 0 failed, 0 skipped** (176 at Phase 2 plus 44 preflight-fix regression tests; the first release's 159 tests were also re-run in a venv produced by `scripts/setup_linux.sh`). Real-clone rehearsal results are in `docs/PHASE2_REPORT.md`.

All tests run against a throw-away dummy repository: a bare "fork" repo plus a working clone whose `origin` URL reads
`https://github.com/me/dummy.git` while an `insteadOf` rule redirects the transport to the local bare repo. No real GitHub
repository, network service or real LLM was used; LLM replies are mocked (`FakeLLM`).

| Test file | Tests | Covers |
|---|---|---|
| `test_config.py` | 16 | config loading, defaults (dry run), mandatory security switches, paid models refused, ≤5 repos, fork≠upstream, shell commands refused, cwd confinement, key-in-config refused, template configs valid and fully disabled |
| `test_knowledge_loader.py` | 7 | all five shipped knowledge bases complete, only relevant files loaded, restricted/verified glob parsing, Onyx `ee` restrictions, Dify/Open WebUI disabled banners, prompt cap, manual update helper |
| `test_repository_manager.py` | 7 | allowlist, path/git validation, dirty tree, wrong remote, missing knowledge, weighted fair rotation |
| `test_git_manager.py` | 27 | GitHub URL parsing, origin/upstream/pushurl verification, dirty detection, automation identity + trailer, push only to `repo-janitor/*` fork branch, refusal for default branch/prefix/mismatch, no force on non-fast-forward, unsafe branch names, diff stats |
| `test_patch_validation.py` | 15 | LLM JSON parsing, exactly-once search/replace, restricted/traversal paths, create-existing refused, rollback, CRLF, no-op/whitespace/comment-only/version-only rejection, size limits, secrets in diff, commit-message/test-ID/file-list validation |
| `test_security.py` | 34 | traversal & absolute paths, symlink escape, permanent restrictions, restricted-beats-allowed, `ee` globs, 8 secret patterns, added-line-only diff scan, sensitive filenames, redaction, command allowlist, scrubbed env, timeout, missing executable |
| `test_runner.py` | 29 | dry run changes nothing, TODO task + minimal context, skip paths, assisted approve/decline, first-push confirmation, autonomous commit+push, failing tests roll back, dirty tree/wrong branch block, restricted/oversized/too-many-files/comment-only/secret proposals rejected, secret file never sent, invalid JSON cooldown, stray files from tests, daily limit, emergency stop, security failure trips stop, overlapping run refused, stale lock recovery, state survives restart, licence-review gate, secrets absent from logs |
| `test_scheduler.py` | 11 | Mon-Fri, 8 h window, per-day deterministic start, outside-window refusal, weekend skipping, interval+jitter bounds, roll to next day, first run shortly after open, tick behaviour, restart recovery (kept plan / weekend off / late wake), stop exits loop, disabled scheduler |
| `test_llm_client.py` | 7 | config errors, usage counting, per-run and daily budgets (persisted), rate limit retries without model switch, hard quota stop, transient retry, secret/oversize prompt refused before any request |
| `test_phase2.py` | 17 | baseline gate (blocks before any LLM request, cleans leftovers, defaults), `{changed_files}` expansion and refusals, task-specific tests, LLM request audit (+ saved prompts), exposure audit (clean and planted-secret cases), `--check-llm` (one small request, no retry, budget), command/path verification |
| `test_cli.py` | 6 | validate/list, status/stop/resume/usage, dry run + summary, typed confirmation for first push, invalid config exit code, `.env` loader |

## Bugs found and fixed during testing
1. `restricted_paths` from `repositories.yaml` were not applied to patches (only the knowledge-base globs were). Fixed in `runner.py`; covered by `test_restricted_edit_rejected_without_emergency_stop`.
2. A scheduler that woke slightly late kept postponing its own run by 30 s every tick. Fixed; covered by `test_scheduler_runs_only_inside_window_and_saves_next_run`.
3. Empty `path` for disabled template entries was rejected by the config loader. Fixed.

## Not tested (be aware)
* **No real LLM call.** No API key was available. The Gemini adapter was checked only for SDK API compatibility (imports, `Client`, `HttpOptions.timeout`, `GenerateContentConfig`, usage fields exist in `google-genai==1.52.0`). The OpenAI-compatible adapter's HTTP path is untested.
* **No real GitHub push.** Pushes were verified only against a local bare repository. `github_manager.verify_fork` (optional) is untested.
* `setup_macos.sh` and `setup_windows.ps1` were not executed (only `setup_linux.sh` was). Windows-specific behaviour (`npm.cmd`, symlink test skipped) is unverified.
* None of the commands in `knowledge/projects/*/COMMANDS.md` / `repositories.example.yaml` were executed against the real upstream projects.
* The knowledge bases were produced by reading upstream pages, not by cloning; see each file's `UNVERIFIED` section.
