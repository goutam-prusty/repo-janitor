# Phase 2: controlled real-world integration test (AnythingLLM first)

**Rules for this phase:** keep `scheduler.enabled: false`, keep `execution.mode: dry_run` (use `--mode assisted` only on the command line in section 5), keep `git.automatic_commit: false` and `git.automatic_push: false`. Enable exactly **one** repository (AnythingLLM). Stop at the first unexpected result.
Run everything from the Repo Janitor folder with the virtualenv active. Replace `goutam-prusty` if your login differs.

**Shell requirement.** The commands below are written for **bash** (Linux, macOS, or Git Bash / WSL2 on Windows). On Windows use Git Bash or WSL2 for this guide; PowerShell equivalents are given where a command is bash-specific (loops, `grep`, `less`, `cp`). `scripts/setup_windows.ps1` and Windows behaviour in general have **not** been executed by the author; treat the first Windows run as part of the test.

**Writes are confined by code.** The template's AnythingLLM entry allows writes only under `server/__tests__/**` (`allowed_paths`); `server/utils/helpers/numbers.js` is listed in `readable_paths` (sent to the LLM as read-only context, never editable); `scan_todos: false` keeps TODO markers out; `server/endpoints/admin.js`, `system.js`, `invite.js`, `server/utils/helpers/updateENV.js` and the other sensitive files are refused by `restricted_paths` and by the `RESTRICTED_PATH_GLOBS` block in the knowledge base. Do not widen these during Phase 2.

## 0. Confirm the install matches the reported tests
```bash
git pull && python -m pytest                       # expect: 220 passed (159 first release + 17 Phase 2 + 44 preflight-fix tests)
python -m app.main --validate-config               # after you have created config/*.yaml (section 1, item 6)
```

## 1. Create and configure the five forks (you do this; Repo Janitor never creates or changes GitHub settings)
1. For each upstream, open it on GitHub → **Fork** → owner = your account → keep the default repository name → tick **"Copy the default branch only"** → *Create fork*.
   CLI alternative: `gh repo fork Mintplex-Labs/anything-llm --clone=false` (same for `infiniflow/ragflow`, `onyx-dot-app/onyx`, `langgenius/dify`, `open-webui/open-webui`).
   Start with **only AnythingLLM**; fork the others later.
2. Leave Actions as GitHub set it up on forks (workflows are disabled until you enable them; Repo Janitor never touches workflows).
3. Create a **fine-grained personal access token** (GitHub → Settings → Developer settings → Fine-grained tokens): *Resource owner* = you, *Repository access* = **Only select repositories** → the forks only, *Permissions* = **Contents: Read and write** (Metadata: Read is added automatically) and nothing else; expiry ≤ 90 days. Store it in your OS credential manager through Git Credential Manager (Windows/macOS: bundled with Git; Linux: install GCM or use an SSH key restricted to your account). Do **not** put it in `.env` (only needed there for the optional `github.verify_fork_via_api`).
4. Clone the fork and add the upstream remote:
```bash
git clone https://github.com/goutam-prusty/anything-llm.git ~/code/anything-llm
cd ~/code/anything-llm
git remote add upstream https://github.com/Mintplex-Labs/anything-llm.git
git remote set-url --push upstream DISABLED          # belt and braces: nothing can push to upstream
git remote -v                                         # origin = your fork, upstream = Mintplex-Labs
git branch --show-current                             # must print: master  (AnythingLLM's default branch)
git status                                            # must be clean
```
5. Install the prerequisites the project needs for its tests (details: `knowledge/projects/anythingllm/COMMANDS.md`), **once, by hand**:
```bash
nvm install && nvm use          # run in the repo ROOT only: root .nvmrc = Node v24.22.2, which matches AnythingLLM's CI. Ignore server/.nvmrc (v18.18.0, stale); do not run nvm use inside server/
yarn install --frozen-lockfile && (cd server && yarn install --frozen-lockfile) && (cd collector && yarn install --frozen-lockfile) && (cd frontend && yarn install --frozen-lockfile)
yarn setup:envs && yarn prisma:setup          # creates ignored .env files and a local SQLite DB; Repo Janitor never runs this
git status                                    # still clean (everything created is git-ignored)
npx jest server/__tests__/utils/helpers       # must be green BEFORE the test (this becomes the baseline)
```
6. `cp config/settings.example.yaml config/settings.yaml`, `cp config/repositories.example.yaml config/repositories.yaml` (PowerShell: `Copy-Item`), then in `repositories.yaml` set only the `anythingllm` entry: `path`, `fork: goutam-prusty/anything-llm`, `enabled: true`. Leave the other four `enabled: false`.

## 2. Verify the knowledge base against the real clone
```bash
python -m app.main --verify-commands anythingllm
```
Expect `OK` for every command and allowed path. Expected: exactly two `WARN` rows, `restricted_paths embed/**` and `restricted_paths browser-extension/**` (git submodules, empty unless initialised); this was computed against a clone at 472b1e3 using the same glob logic, not run through the command itself. Any other `WARN` means your checkout differs from the verified tree: read it before continuing. Any `FAIL` means the knowledge base or config is wrong for your checkout: fix the config, do not proceed. Then spot-check by hand: `grep -rnE "TODO|FIXME" server/endpoints collector/utils` (PowerShell: `Select-String -Path server/endpoints/*,collector/utils/* -Pattern 'TODO|FIXME' -Recurse`) and compare with `knowledge/projects/anythingllm/TASK_PLAYBOOK.md`.

## 3. Gemini connectivity with a strict budget
Edit `config/settings.yaml` for this phase: `llm.model` = a model that is **free on your account** (check Google AI Studio's rate-limit/usage page), `daily_request_budget: 6`, `max_requests_per_run: 2`, `save_prompts: true`. Put the key in `.env` as `GEMINI_API_KEY=...`.
```bash
python -m app.main --check-llm      # exactly ONE request, <= 64 output tokens, no repository content
python -m app.main --show-usage     # requests: 1
```
Pass: JSON reply `{"status": "ok"}` (or similar) and usage shows 1 request. If you see a quota/permission error, stop: do not switch to a paid model.

## 4. Dry run on AnythingLLM
The template already contains one verified, configured task (`test-to-non-negative-number`: a unit test for `server/utils/helpers/numbers.js`). It is allowed by AnythingLLM's ALLOWED_TASKS and touches only `server/__tests__/`.
```bash
python -m app.main --dry-run --repo anythingllm
```
Flow: validation → baseline (`jest_helpers`) → one LLM request → patch → `jest_related` + `lint_server` → the full diff is printed → working tree restored. Record: modified paths, `+/-` line counts, test results, `result:` line.
Review the diff yourself against this checklist: only `server/__tests__/utils/helpers/numbers.test.js`; ≤ 50 lines; no change to `numbers.js`; assertions match the real behaviour of the helper (read it); no secrets; no comment-only/whitespace changes.
The LLM may legitimately answer *skip*, or propose something that fails validation: that is a valid outcome, record it.
A dry run **does not consume the task**: you may repeat it, and the later assisted run will pick the same task. (Only a dry run that *failed validation* is remembered, and only by other dry runs, to avoid repeating a failing request.)

## 5. Assisted run, commit and push to your fork only
**5a. Pre-push checks and snapshot (do this before the assisted run).** From the AnythingLLM clone:
```bash
git config --show-origin --get-regexp '^url\.'     # expect NO output. Any url.*.insteadOf / pushInsteadOf rule can redirect pushes.
git remote get-url --push origin                    # must print https://github.com/goutam-prusty/anything-llm.git (the EFFECTIVE push URL)
git config --get commit.gpgsign                     # if "true", your signing tool must work non-interactively, or the commit step will fail (the run then reports an error and cleans up)
ls .git/hooks | grep -v '\.sample$'                 # list active hooks; they run during the agent's commit and push (with a scrubbed environment)
mkdir -p ~/janitor-snapshots && {
  echo "origin master:   $(git ls-remote origin refs/heads/master)"
  echo "upstream master: $(git rev-parse upstream/master)"
  echo "local HEAD:      $(git rev-parse HEAD)"
  echo "origin refs:"; git ls-remote origin
} | tee ~/janitor-snapshots/before-push.txt
```
Repo Janitor itself also refuses to commit or push if the effective push URL is not your fork (it checks `git remote get-url --push`, not only the configured URL). PowerShell: replace the `mkdir/{ }` block by running each `git` line and saving the output with `| Tee-Object $HOME\janitor-snapshots\before-push.txt`.

**5b. The run.** Assisted mode commits and pushes **after your explicit approval** (typing `yes`) even though `git.automatic_push` stays `false`: that setting only governs autonomous mode. The first push to each fork additionally needs `--confirm-push`.
```bash
python -m app.main --confirm-push anythingllm            # shows fork, upstream, identity; type: yes
python -m app.main --run-once --repo anythingllm --mode assisted    # read the diff, type: yes to approve
```
If the commit fails (hook, signing) or the push is rejected, the outcome is `error` with a short reason; a failed commit leaves no branch and no changes behind, a failed push keeps the local commit on its branch.
Verify (all must hold):
```bash
git branch --show-current                          # master again, tree clean
git branch --list 'repo-janitor/*'                 # the local automation branch
git ls-remote origin                               # compare with ~/janitor-snapshots/before-push.txt: the master line is IDENTICAL; the only new ref is refs/heads/repo-janitor/<date>-<slug>
git rev-parse upstream/master                      # equals the "upstream master" line of the snapshot
git ls-remote upstream | head -3                   # (read-only) nothing of yours appears
git log -1 --format='%an <%ae> | %cn | %B' repo-janitor/<branch>   # Repo Janitor Bot + "Automated-by: repo-janitor"
git diff --stat master repo-janitor/<branch>       # only server/__tests__/utils/helpers/numbers.test.js
```
On GitHub: your fork → Branches → the new branch exists; the default branch has no new commit; there is no pull request. If you want to discard the test, delete the branch yourself (`git push origin --delete repo-janitor/<branch>` is a manual action; the agent never deletes branches).

## 6. Emergency stop, budget limits, restart recovery (no scheduler, no autonomous mode)
```bash
python -m app.main --stop && python -m app.main --status        # emergency stop: ACTIVE
python -m app.main --dry-run --repo anythingllm                  # result: stopped, and --show-usage shows NO new request
python -m app.main --resume
# Budget: set llm.daily_request_budget to the current "requests" value from --show-usage, then:
python -m app.main --check-llm                                   # error: daily request budget reached  (no request sent)
```
Restart recovery without starting the scheduler (uses a simulated clock and a throw-away state dir: copy your `settings.yaml` to `config/phase2_probe.yaml` and change `paths.state_dir` to `state_probe`):
```bash
for s in plan restart_same_day late_wake weekend_off after_window; do python scripts/phase2_scheduler_probe.py config/phase2_probe.yaml $s; done
```
PowerShell: `foreach ($s in 'plan','restart_same_day','late_wake','weekend_off','after_window') { python scripts/phase2_scheduler_probe.py config/phase2_probe.yaml $s }`. Run with no arguments, the script prints its usage.
Expected: `plan` records a next run inside the window; `restart_same_day` runs the due slot once and plans ~90-165 minutes later; `late_wake` runs; `weekend_off` and `after_window` do not run and plan for the next Monday window.

## 7. Exposure audit
```bash
python -m app.main --audit-exposure        # expect: PASS: nothing exposed  (exit code 0)
ls logs/prompts && less logs/prompts/<latest>.txt    # read EXACTLY what was sent to Gemini (PowerShell: Get-ChildItem logs/prompts; Get-Content <file>)
grep -c "$GEMINI_API_KEY" logs/*.log logs/*.jsonl logs/prompts/* state/state.json   # every count must be 0 (bash). PowerShell: `Select-String -Path logs/*,state/state.json -Pattern $env:GEMINI_API_KEY -SimpleMatch` must print nothing
```
In the saved prompt, confirm: only the 5 global rule files and 3 AnythingLLM knowledge files, the task, the command IDs, and the 2 source files listed in `logs/llm_audit.jsonl` (`files_sent`). Turn `save_prompts` back to `false` afterwards (prompts contain project text, not secrets, but keep logs small).

## Pass/fail summary
| # | Check | Pass criterion |
|---|---|---|
| 1 | tests | 220 passed |
| 2 | forks | origin = your fork, effective push URL = your fork, no `url.*` rewrites, upstream push disabled, clean tree, snapshot saved |
| 3 | verify-commands | no FAIL |
| 4 | check-llm | 1 request, valid reply |
| 5 | dry run | diff within limits, tests green, tree restored |
| 6 | assisted push | branch only on your fork, default branch hash unchanged |
| 7 | stop/budget/restart | stopped = 0 requests; budget refuses locally; probe as expected |
| 8 | audit | PASS and manual prompt review OK |
Only after all rows pass should you consider a longer assisted period for AnythingLLM. Enabling autonomous mode and the scheduler is a separate, later decision.

## Stop conditions (stop and investigate, do not retry blindly)
`security_stop` outcome (including "effective push URL" errors), `--audit-exposure` finding, a diff outside `server/__tests__/`, any push to a ref other than `refs/heads/repo-janitor/*`, quota or permission errors from Gemini.
