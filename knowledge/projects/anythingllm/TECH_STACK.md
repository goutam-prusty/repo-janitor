# AnythingLLM - Tech Stack

Language: JavaScript (Node.js, CommonJS in server/collector). Flow type annotations are supported (flow-bin, flow-remove-types, hermes-eslint, `.flowconfig` present). Sources: package.json files below; https://api.github.com/repos/Mintplex-Labs/anything-llm/contents/server

## Root (https://raw.githubusercontent.com/Mintplex-Labs/anything-llm/master/package.json)
- Node `>=18`; devDeps: concurrently ^9.1.2, jest ^29.7.0; Yarn workspaces-like scripts (each package has its own yarn.lock).

## Server (https://raw.githubusercontent.com/Mintplex-Labs/anything-llm/master/server/package.json)
- Node `>=18.12.1`; express ^4.21.2; prisma / @prisma/client 5.3.1; jsonwebtoken ^9.0.0; winston ^3.13.0.
- LLM/AI: langchain 0.1.36, @langchain/* (openai, anthropic, community, core, textsplitters), openai 4.95.1, @anthropic-ai/sdk ^0.39.0, ollama ^0.6.3, @modelcontextprotocol/sdk ^1.24.3, @xenova/transformers ^2.14.0, elevenlabs.
- Vector DB clients: @lancedb/lancedb 0.15.0, @pinecone-database/pinecone ^2.0.1, @qdrant/js-client-rest 1.18.0, chromadb ^2.0.1, weaviate-ts-client ^1.4.0, @zilliz/milvus2-sdk-node 2.3.5, @datastax/astra-db-ts ^0.1.3.
- Tooling: nodemon ^2.0.22, cross-env, eslint 9, prettier ^3.0.3, eslint-plugin-unused-imports.
- No test framework in server devDependencies; jest comes from the root.

## Frontend (https://raw.githubusercontent.com/Mintplex-Labs/anything-llm/master/frontend/package.json)
- react ^18.2.0, react-router-dom ^6.3.0, vite ^4.3.0, tailwindcss ^3.3.1, i18next ^23 / react-i18next ^14, @tremor/react, recharts, markdown-it, dompurify, onnxruntime-web.
- No `engines` field; no test script (scripts: start, dev, build, lint:check, lint, preview).

## Collector (https://raw.githubusercontent.com/Mintplex-Labs/anything-llm/master/collector/package.json)
- Node `>=18.12.1`; express ^4.21.2; puppeteer ~21.5.2, sharp ^0.33.5, tesseract.js ^6, pdf-parse, officeparser, mammoth, youtubei.js, youtube-transcript-plus, turndown 7.2.4; prettier ^2.4.1 (differs from server/frontend ^3).

## Formatting/lint
- Prettier (https://raw.githubusercontent.com/Mintplex-Labs/anything-llm/master/.prettierrc): 2 spaces, LF, semicolons, double quotes, width 80, ES5 trailing commas, Flow parser for js/mjs/jsx.
- Root ESLint flat config (https://raw.githubusercontent.com/Mintplex-Labs/anything-llm/master/eslint.config.js): hermes parser, react/hooks/flow recommended, prettier warnings; ignores node_modules, dist, storage.
- Server ESLint (https://raw.githubusercontent.com/Mintplex-Labs/anything-llm/master/server/eslint.config.mjs): recommended + prettier as error, unused imports/vars as error (names starting `_` exempt), ignores `__tests__/**`, `public/**`.

## Runtime/CI
- CI uses Node 24 for tests/lint (https://raw.githubusercontent.com/Mintplex-Labs/anything-llm/master/.github/workflows/run-tests.yaml); BARE_METAL.md says Node v18 + Yarn (https://raw.githubusercontent.com/Mintplex-Labs/anything-llm/master/BARE_METAL.md).
- Docker, GitHub Actions (workflows: build-and-push-image, build-and-push-image-semver, build-qa-tag, check-package-versions, check-translations, cleanup-qa-tag, lint, run-tests, sponsors; https://api.github.com/repos/Mintplex-Labs/anything-llm/contents/.github/workflows).
- Database: SQLite implied by `server/storage/anythingllm.db` in `prisma:reset`; provider line in schema.prisma not read.

## UNVERIFIED
- Exact Node version in `.nvmrc` files (not read).
- SQLite as Prisma provider (inferred from file name only).
- Contents of `.flowconfig`, `nodemon.json`, `.editorconfig`.
