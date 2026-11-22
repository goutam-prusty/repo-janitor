# Dify - Task Playbook

> **AUTONOMOUS MODIFICATION DISABLED: custom license requires compliance review.** Everything below is reference only; no action until the user completes review.

Only evidence-backed opportunities are listed. No source-level TODO/FIXME comments were located (code search was not available without cloning), so none are claimed.

## Evidence-backed opportunities (open issues labeled `good first issue`)
Source for the list: GitHub search API (https://api.github.com/search/issues?q=repo:langgenius/dify+label:%22good+first+issue%22+state:open). Issues are titles only, not read in detail unless noted; confirm state and scope before use.

| Issue | Title | Notes |
|---|---|---|
| https://github.com/langgenius/dify/issues/43768 | bump to python 3.14 | Read: pins in `api/pyproject.toml`, API Dockerfile, `dify-agent`; commenters report dependency blockers (`aliyun-log-python-sdk`, `chromadb` 0.5.x). Touches lockfile and Docker: restricted. |
| https://github.com/langgenius/dify/issues/43787 | bump chromadb to 1.x | Label `review: high`; dependency/lockfile change: restricted. |
| https://github.com/langgenius/dify/issues/45585 | too much Mock(spec= | Test-hygiene; CI guard `check_no_spec_mock.py` exists (https://raw.githubusercontent.com/langgenius/dify/main/.github/workflows/style.yml). |
| https://github.com/langgenius/dify/issues/45584 | [Chore/Refactor] use sqlalchemy engine | Backend refactor; read backend docs first. |
| https://github.com/langgenius/dify/issues/45583 | dep inject in current flask | Backend refactor. |
| https://github.com/langgenius/dify/issues/45166 | rewrite property to accept session: Session as parameter | Backend refactor. |
| https://github.com/langgenius/dify/issues/46769 | some type err | Type error cleanup; vague, read issue first. |
| https://github.com/langgenius/dify/issues/33092 | [Refactor/Chore] replace json.load by pydantic | Labels include help wanted. |

## Documented gaps
- Backend architecture says new code must not go into the legacy execution kernel and touched use cases should migrate to slices, deleting replaced code (https://raw.githubusercontent.com/langgenius/dify/main/docs/BACKEND_ARCHITECTURE.md). Large and owner-reviewed; not a small task.
- CI workflow uses Python 3.12 for API tests while pyproject targets `~=3.13.0` (https://raw.githubusercontent.com/langgenius/dify/main/.github/workflows/api-tests.yml; https://raw.githubusercontent.com/langgenius/dify/main/api/pyproject.toml). Observation from fetch summaries; verify, and it lives in `.github/` (restricted).

## Good task shapes (when enabled)
- Linked-issue, single-concern change with a test where regression risk justifies it, PR body with `Fixes #N` and own-words verification (https://raw.githubusercontent.com/langgenius/dify/main/CONTRIBUTING.md).
- Small unit-test cleanup limited to one module, run with `make test TARGET_TESTS=...` (https://raw.githubusercontent.com/langgenius/dify/main/AGENTS.md in api/AGENTS.md).
- Typo fixes (exempt from prior discussion per PR template: https://raw.githubusercontent.com/langgenius/dify/main/.github/pull_request_template.md).

## Changes to reject
- No linked issue or prior discussion (PR template says it may be closed).
- Bulk, low-quality or repetitive AI-generated PRs (CONTRIBUTING.md).
- Edits to LICENSE, frontend logo/copyright (LICENSE).
- Hand edits to generated contracts or generated icons; handwritten REST helpers in web (https://raw.githubusercontent.com/langgenius/dify/main/web/AGENTS.md).
- New SQLAlchemy models not inheriting `TypeBase`; config/storage/HTTP outside the mandated modules (https://raw.githubusercontent.com/langgenius/dify/main/api/AGENTS.md).
- New code in the legacy execution kernel (BACKEND_ARCHITECTURE.md).
- Dependency, migration, workflow, Docker changes without owner approval (see RESTRICTED_AREAS.md).

## UNVERIFIED
- Current open/closed state of issues other than #43768 (fetched via API summary).
- Real TODO/FIXME comments in code.
- Whether any issue is already claimed or has an open PR.
