# Onyx - Project Overview

Repo: https://github.com/onyx-dot-app/onyx (branch main). Evidence gathered 2026-11 via WebFetch of raw files. Anything not read is marked UNVERIFIED.

## What it is
- Open-source knowledge and context layer for teams and AI agents. It connects to 50+ apps, indexes content with metadata and permissions, and exposes it to search and LLM tools. Source: https://raw.githubusercontent.com/onyx-dot-app/onyx/main/README.md
- Formerly named Danswer (AGENTS.md calls it "formerly Danswer"; the LICENSE copyright holder is DanswerAI, Inc.). Sources: https://raw.githubusercontent.com/onyx-dot-app/onyx/main/AGENTS.md , https://raw.githubusercontent.com/onyx-dot-app/onyx/main/LICENSE

## Feature areas (README)
- Agentic RAG with hybrid index, Deep Research, custom agents, web search, external actions and MCP, sandbox/artifacts/voice.
- Enterprise features: SSO, RBAC, analytics, query history, whitelabeling.
- Access points: web and desktop apps, Slack and Discord bots, MCP server, Chrome extension, embeddable widget.
- Source: https://raw.githubusercontent.com/onyx-dot-app/onyx/main/README.md

## Editions
- Community Edition: MIT, covers core RAG, AI chat, agents, actions (README).
- Enterprise Edition: extra features for larger orgs; code lives under directories named `ee`, under the Onyx Enterprise License (LICENSE).
- Details and path lists: see RESTRICTED_AREAS.md.

## Deployment modes
- Standard (full indexing, workers, model servers, Redis, MinIO) and Lite (<1GB RAM chat UI, cannot index). Docker, Kubernetes, Helm/Terraform. Source: README (URL above).

## Top-level layout (from AGENTS.md)
- `backend/` FastAPI + Celery; `web/` Next.js (also `desktop/` Tauri); `mobile/` React Native/Expo; `documentation/` Mintlify docs; `.agents/` shared skills, hooks and feature-map. Source: https://raw.githubusercontent.com/onyx-dot-app/onyx/main/AGENTS.md
- Public mirror `onyx-dot-app/onyx-foss` is produced daily from main with `backend/ee` removed. Source: https://raw.githubusercontent.com/onyx-dot-app/onyx/main/.github/workflows/sync_foss.yml and https://raw.githubusercontent.com/onyx-dot-app/onyx/main/backend/scripts/make_foss_repo.sh

## Release
- Loosely follows SemVer; Docker images pushed to DockerHub on every tag. Source: https://raw.githubusercontent.com/onyx-dot-app/onyx/main/CONTRIBUTING.md

## UNVERIFIED
- Contents of `mobile/`, `desktop/`, `.agents/feature-map/` (referenced but not read).
- Current open issue counts, roadmap.
