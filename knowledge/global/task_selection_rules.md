# Task Selection Rules (global)

Valid sources, in order of preference:
1. Tasks the owner configured explicitly for the repository (`tasks:` in repositories.yaml).
2. TODO/FIXME markers inside allowed paths that describe a concrete, bounded fix.
3. Items listed with evidence in the project's TASK_PLAYBOOK.md.

A task is acceptable only if all of these hold:
- It touches at most the configured number of files and changed lines.
- It lies inside allowed paths and outside restricted paths.
- It can be validated by an allowlisted command, or is documentation-only.
- It was not already attempted and rejected recently.
- It is not a rewrite, migration, dependency change or formatting sweep.

If no task qualifies, the run is skipped and logged as `skipped: no valid task`.
Do not lower these standards to produce a commit.
