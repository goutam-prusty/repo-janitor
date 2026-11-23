# AnythingLLM - Architecture

## Three processes (README)
- `frontend` (Vite/React) talks to `server` (Express); `collector` (Express) parses uploaded documents. (https://raw.githubusercontent.com/Mintplex-Labs/anything-llm/master/README.md)
- Root `yarn dev` runs server, frontend and collector together via `npx concurrently` (https://raw.githubusercontent.com/Mintplex-Labs/anything-llm/master/package.json).

## Server layout (https://api.github.com/repos/Mintplex-Labs/anything-llm/contents/server)
Entries: `__tests__`, `endpoints`, `jobs`, `middleware`, `models`, `prisma`, `storage`, `swagger`, `utils`, `index.js`, `eslint.config.mjs`, `.env.example`, `.flowconfig`, `.nvmrc`, `nodemon.json`, `jsconfig.json`.

### Entry point (https://raw.githubusercontent.com/Mintplex-Labs/anything-llm/master/server/index.js)
- Loads dotenv (`.env.development` when `NODE_ENV=development`), `cors({origin:true})`, body parsers with a 3GB limit, optional HTTPS (`ENABLE_HTTPS`) else express-ws.
- All route modules mount under `/api` (system, workspaces, workspaceThreads, chat, admin, document, embedManagement, agent*, mcpServers, scheduledJobs, memory, developer API, browserExtension, embedded, etc.).
- Production serves static `public` with `X-Frame-Options: DENY`; dev has a `POST /api/v/:command` debug route exposing vector DB methods.
- Port: `SERVER_PORT`, default 3001.

### endpoints (https://api.github.com/repos/Mintplex-Labs/anything-llm/contents/server/endpoints)
Files such as admin.js, chat.js, document.js, system.js, workspaces.js, workspaceThreads.js, mcpServers.js, modelRouter.js, scheduledJobs.js, memory.js, telegram.js; dirs `api`, `embed`, `experimental`, `extensions`, `mobile`, `utils`.

### models (https://api.github.com/repos/Mintplex-Labs/anything-llm/contents/server/models)
35 files, e.g. user.js, workspace.js, workspaceChats.js, documents.js, vectors.js, systemSettings.js, apiKeys.js, invite.js, temporaryAuthToken.js, passwordRecovery.js, modelRouter.js, memory.js, scheduledJob.js, embedConfig.js.

### utils
CORRECTION: an earlier version listed names taken from `server/__tests__/utils` (the test tree), which wrongly included `SQLConnectors` as a `server/utils` directory. Directory listing of `server/utils` in a clone at 472b1e3: AiProviders, BackgroundWorkers, DocumentManager, EmbeddingEngines, EmbeddingRerankers, EmbeddingWorkerManager.js, EncryptionManager, ImageGenerators, MCP, PasswordRecovery, PushNotifications, SpeechToText, TextSplitter, TextToSpeech, agentFlows, agents, boot, browserExtension, chats, collectorApi, comKey, database, files, helpers, http, logger, memories, middleware, prisma, router, telegramBot, telemetry, themePalettes, userLocale.js, vectorDbProviders, vectorStore. The SQL connectors live in `server/utils/agents/aibitat/plugins/sql-agent/SQLConnectors/`.
`utils/helpers` contains: index.js, updateENV.js, tiktoken.js, customModels.js, chat/, admin/, modelPricing/, reasoningEffort.js, etc. (https://api.github.com/repos/Mintplex-Labs/anything-llm/contents/server/utils/helpers).

## Provider selection by env var (https://raw.githubusercontent.com/Mintplex-Labs/anything-llm/master/server/utils/helpers/index.js)
- `getVectorDbClass`: `VECTOR_DB`, default `lancedb`; supports pinecone, chroma, chromacloud, lancedb, weaviate, qdrant, milvus, zilliz, astra, pgvector; unknown value logs an error and falls back to LanceDB.
- `getLLMProvider`: `LLM_PROVIDER`, default `openai`; ~38 providers (openai, azure, anthropic, gemini, ollama, bedrock, generic-openai, litellm, ... vertex). `anythingllm-router` throws unless resolved through `resolveProviderConnector`.
- `getEmbeddingEngineSelection`: `EMBEDDING_ENGINE` (openai, azure, localai, ollama, native, lmstudio, cohere, voyageai, litellm, mistral, generic-openai, gemini, openrouter, lemonade); unknown values silently fall back to NativeEmbedder.

## Vector DB adapter shape
LanceDB adapter is a class `LanceDb extends VectorDatabase` with connect/heartbeat, similarity search (cosine, optional rerank), addDocumentToNamespace, deleteDocumentFromNamespace, namespace management, curateSources (https://raw.githubusercontent.com/Mintplex-Labs/anything-llm/master/server/utils/vectorDbProviders/lance/index.js).

## Data
- Prisma with `server/prisma/{migrations,schema.prisma,seed.js}` (https://api.github.com/repos/Mintplex-Labs/anything-llm/contents/server/prisma?ref=master). DB file path implied by `prisma:reset`: `server/storage/anythingllm.db` (root package.json).
- `server/storage/documents` is a cache of collector output: JSON files, only required key `pageContent`, other keys become vector metadata, `published` reserved for timestamps (https://raw.githubusercontent.com/Mintplex-Labs/anything-llm/master/server/storage/documents/DOCUMENTS.md).

## Collector (https://api.github.com/repos/Mintplex-Labs/anything-llm/contents/collector?ref=master)
`__tests__`, `convertAudioToWav`, `extensions`, `hotdir`, `middleware`, `processLink`, `processRawText`, `processSingleFile`, `storage`, `utils`, `index.js`.

## Auth middleware (https://raw.githubusercontent.com/Mintplex-Labs/anything-llm/master/server/utils/middleware/validatedRequest.js)
Multi-user: Bearer JWT, user lookup, rejects suspended users. Single-user: skipped in dev or if `AUTH_TOKEN`/`JWT_SECRET` unset; else JWT `p` claim checked against bcrypt hash of `AUTH_TOKEN`.

## UNVERIFIED
- The 16-dir listing came back for a request to `server/__tests__/utils`; it may be `server/utils` (earlier direct `server/utils` fetch failed). Names of `server/utils/AiProviders`, `EmbeddingEngines`, per-provider files: listing fetches failed.
- Whether `EmbeddingEngines` is a directory (README lists embedders; path not read).
- Frontend internal structure (`frontend/src`): not read.
