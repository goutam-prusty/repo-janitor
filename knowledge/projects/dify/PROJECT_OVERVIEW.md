# Dify - Project Overview

> **AUTONOMOUS MODIFICATION DISABLED: custom license requires compliance review.**
> Autonomous changes stay disabled until the user completes the license review.

Repo: https://github.com/langgenius/dify (branch `main`). Research date: 2026-11-21.

## What it is
- Platform for building agentic workflows and RAG pipelines, with model and tool support in one workspace; deployable on cloud, VPC or self-hosted (https://github.com/langgenius/dify).
- README key features: Workflow, Model support, Prompt IDE, RAG Pipeline, Agent, LLMOps, Backend-as-a-Service (https://github.com/langgenius/dify).
- Quick start needs 2+ CPU cores, 4+ GiB RAM, Docker Compose v2.24.0+ (https://github.com/langgenius/dify).
- Scale signals: roughly 160k stars, 25k forks, 14.5k commits at fetch time (https://github.com/langgenius/dify).

## Root layout (verified listing)
- Dirs: `.agents/skills`, `.claude`, `.devcontainer`, `.github`, `.vite-hooks`, `.vscode`, `api`, `cli`, `dev`, `dify-agent-runtime`, `dify-agent`, `docker`, `docs`, `e2e`, `images`, `packages`, `scripts`, `sdks`, `skills`, `web` (https://github.com/langgenius/dify).
- Files: `Makefile`, `package.json`, `pnpm-lock.yaml`, `pnpm-workspace.yaml`, `AGENTS.md`, `CONTRIBUTING.md`, `LICENSE`, `SECURITY.md`, `codecov.yml`, `eslint.config.mjs`, `knip.config.ts` (https://github.com/langgenius/dify).
- Per AGENTS.md: `api/` backend, `web/` frontend, `docker/` deployment assets, `dify-agent/` standalone agent backend, `cli/` command line, `e2e/` end-to-end tests (https://raw.githubusercontent.com/langgenius/dify/main/AGENTS.md).

## License summary (read from LICENSE)
"Dify Open Source License": Apache 2.0 plus additional conditions (https://raw.githubusercontent.com/langgenius/dify/main/LICENSE):
1. Commercial use is allowed (including as a backend or internal enterprise platform), but a separate commercial license from the producer is required if the 1(a) condition applies.
2. 1(a) Multi-tenant: running a multi-tenant service on the source code needs written authorization. A "tenant" is defined as one workspace.
3. 1(b) Frontend branding: when using the frontend (`web/` directory for source installs, or the web image for Docker), the logo and copyright notices in the console and apps must not be removed or altered.
4. 2(a) Contributors agree the producer may adjust the open-source terms to be stricter or looser.
5. 2(b) Contributors agree their contributions may be used commercially, including in cloud offerings.
6. The page also notes an appearance patent on the interactive design, separate from the license.
Everything else follows Apache 2.0.

Implication for the agent: code under `web/` touching logo/copyright, and any contribution, carries license consequences. Not reviewed by a human yet; hence modification disabled.

## Contribution agreement status
- CONTRIBUTING.md tells contributors to read "License and Contributor Agreement" (the LICENSE) and does not describe a separate CLA signing flow (https://raw.githubusercontent.com/langgenius/dify/main/CONTRIBUTING.md). Contribution terms are the LICENSE Section 2.

## UNVERIFIED
- Language breakdown of the repo (GitHub page did not return it).
- Whether a CLA bot comments on PRs (not seen in files read).
- Current release/version number of the product (web package.json shows `dify-web` 1.20.0 only: https://raw.githubusercontent.com/langgenius/dify/main/web/package.json).
