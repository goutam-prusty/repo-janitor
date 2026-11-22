# AnythingLLM - Project Overview

Repo: https://github.com/Mintplex-Labs/anything-llm
Default branch: `master` (confirmed by BARE_METAL update step `git pull origin master`: https://raw.githubusercontent.com/Mintplex-Labs/anything-llm/master/BARE_METAL.md ; raw URLs on `master` resolve).
License: MIT, "Copyright (c) Mintplex Labs Inc." (https://raw.githubusercontent.com/Mintplex-Labs/anything-llm/master/LICENSE); root package.json also says MIT (https://raw.githubusercontent.com/Mintplex-Labs/anything-llm/master/package.json).

## What it is
- An all-in-one AI application from Mintplex Labs: chat with documents, run AI agents, multi-user management. Ships as a desktop app (Mac/Windows/Linux), an Android app, and a self-hosted deployment. (https://raw.githubusercontent.com/Mintplex-Labs/anything-llm/master/README.md)

## Features named in the README
- Built-in local LLM engine (CPU/GPU), dynamic model routing, automatic and user-managed memories, scheduled tasks (cron), intelligent tool selection, no-code agent builder, MCP compatibility, multi-modal models. (README URL above)
- Multi-user permissioning, custom themes, embeddable chat widget (Docker version only), document support (PDF, TXT, DOCX...), developer API. (README URL above)
- Telemetry: PostHog, disable with `DISABLE_TELEMETRY`. (README URL above)

## Supported provider families (README)
- LLMs: many incl. OpenAI, Anthropic, AWS Bedrock, Azure OpenAI, Gemini, Mistral, Groq, Cohere, Ollama, LM Studio.
- Embedders: AnythingLLM Native (default), OpenAI, Azure OpenAI, Gemini, Ollama, LM Studio, Cohere, Voyage AI, Mistral, generic OpenAI-compatible.
- Vector DBs: LanceDB (default), PGVector, Astra DB, Pinecone, Chroma, Weaviate, Qdrant, Milvus, Zilliz.
(Source: README URL above)

## Repository layout (README, confirmed by contents listing)
- `frontend` - Vite + React UI.
- `server` - Node.js Express server (interactions, vector DB management, LLM calls).
- `collector` - Node.js Express server that parses uploaded documents.
- `docker` - Docker instructions/build.
- `embed` - submodule, https://github.com/Mintplex-Labs/anythingllm-embed.git (branch `main`).
- `browser-extension` - submodule, https://github.com/Mintplex-Labs/anythingllm-extension.git.
(Sources: README; https://raw.githubusercontent.com/Mintplex-Labs/anything-llm/master/.gitmodules)

Other root entries seen: `.devcontainer`, `.github`, `cloud-deployments`, `extras`, `images`, `locales`, `jest.config.cjs`, `eslint.config.js`, `.prettierrc`, `BARE_METAL.md`, `SECURITY.md`, `TERMS_SELF_HOSTED.md`, `pull_request_template.md` (https://api.github.com/repos/Mintplex-Labs/anything-llm/contents/).

## Governance signals
- Strict contribution gating (linked issue, feature pre-approval, no autonomous-agent commit signatures): see CONTRIBUTION_GUIDELINES.md.
- Bare-metal deployment is explicitly unsupported by the core team (https://raw.githubusercontent.com/Mintplex-Labs/anything-llm/master/BARE_METAL.md).

## UNVERIFIED
- Release cadence, version number, star counts, roadmap: not read.
- Whether `docker/` and `cloud-deployments/` contents are in scope for outside contributors: not read.
