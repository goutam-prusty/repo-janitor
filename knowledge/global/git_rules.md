# Git Rules (global)

- Commit messages use Conventional Commits: `fix:`, `test:`, `docs:`, `refactor:` (rare), `chore:` (rare).
  Subject at most 72 characters, imperative mood, no trailing period; a short body explains why.
- Unless the project's CONTRIBUTION_GUIDELINES.md says otherwise, one logical change per commit.
- Commits are authored by the configured automation identity. They are never attributed to the
  human owner unless the owner explicitly approved that specific change in assisted mode and the
  configuration enables it. History is never rewritten.
- Work lands on a new branch `repo-janitor/<slug>` in the fork. No force-push, no remote branch
  deletion, no push to upstream, no push to the default branch.
- Never run git operations that discard changes (`reset --hard`, `clean`, `checkout .`) on a
  tree with human modifications. A dirty tree stops the run.
- Pull requests to upstream are never opened automatically.
