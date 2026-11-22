# Open WebUI - Project Overview

> **AUTONOMOUS MODIFICATION DISABLED: license/branding conditions pending review.**

Upstream: https://github.com/open-webui/open-webui (default branch `main`; contributor PRs target `dev` per https://docs.openwebui.com/contributing/).

## What it is
- A self-hosted AI interface described by its README as "a home for AI"; extensible, can run fully offline; works with Ollama and OpenAI-compatible APIs (https://github.com/open-webui/open-webui).
- Repo topics hint at RAG, MCP, Ollama, OpenAI API, OpenAPI (https://github.com/open-webui/open-webui). Repo had roughly 158.8k stars / 23.1k forks when read (same URL).
- Related projects listed in README: Open Terminal, Knowledge Base Sync (oikb), Open WebUI Computer (same URL).

## Root layout (as read)
- Folders: `.github`, `backend`, `crypto/encryption`, `docs`, `scripts`, `src`, `static`, `test/test_files/image_gen` (https://github.com/open-webui/open-webui).
- Build/config: `Dockerfile`, `Makefile`, `package.json`, `package-lock.json`, `pyproject.toml`, `uv.lock`, `hatch_build.py`, `vite.config.ts`, `svelte.config.js`, `tailwind.config.js`, `.env.example` (same URL).
- Legal/community: `LICENSE`, `LICENSE_HISTORY`, `LICENSE_NOTICE`, `CONTRIBUTOR_LICENSE_AGREEMENT`, `CODE_OF_CONDUCT.md`, `TROUBLESHOOTING.md`, `CHANGELOG.md` (same URL).
- Many `docker-compose.*.yaml` variants and `docker-*.sh` helper scripts (same URL).

## License finding (own-words summary)
- The current `LICENSE` is a custom "Open WebUI License": BSD-3-style redistribution terms plus a branding clause (https://raw.githubusercontent.com/open-webui/open-webui/main/LICENSE).
- Branding clause: licensees may not alter, remove, obscure or replace "Open WebUI" branding (name, logo, identifiers) in any deployment or distribution; doing so is a material breach, unless (i) total end users stay at or below 50 in any rolling 30 days, (ii) the copyright holder gave prior written permission, or (iii) an enterprise license permits it (same URL).
- Version split: before commit `a76068d` = MIT; `a76068d` through `60d84a3` = BSD-3-Clause style; after `60d84a3` = Open WebUI License (https://raw.githubusercontent.com/open-webui/open-webui/main/LICENSE_NOTICE, https://raw.githubusercontent.com/open-webui/open-webui/main/LICENSE_HISTORY). Note LICENSE_HISTORY as fetched was ambiguous about overlap (see UNVERIFIED).
- Contributors are bound by the CLA (grant of perpetual, irrevocable copyright+patent license to Open WebUI Inc., incl. sublicensing and commercial use) (https://raw.githubusercontent.com/open-webui/open-webui/main/CONTRIBUTOR_LICENSE_AGREEMENT).
- pyproject classifier: "Other/Proprietary License" (https://raw.githubusercontent.com/open-webui/open-webui/main/pyproject.toml).
- See RESTRICTED_AREAS.md for the branding files/strings that must never be altered.

## Contribution stance
- Code PRs require an explicit maintainer request (i18n-only is the exception); unsolicited PRs are generally closed without review (https://docs.openwebui.com/contributing/, https://raw.githubusercontent.com/open-webui/open-webui/main/CODE_OF_CONDUCT.md).
- Security reports go via GitHub security advisories only (https://github.com/open-webui/open-webui).

## UNVERIFIED
- Whether any fork of this repo used by the agent is subject to the 50-user exemption.
- Full feature list (README captured without it).
- Exact LICENSE wording (read only through a summarizing fetch, not verbatim).
