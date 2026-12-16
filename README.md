# AgriVibe

## Requirements

- Python 3.12 and [uv](https://docs.astral.sh/uv/)
- Docker with Compose v2
- OpenAI and Pinecone API keys
- Copernicus Data Space OAuth client credentials

## Run locally

```bash
cd fieldsat
uv sync
cp .env.example .env
uv run fieldsat --transport http --port 8001
```

```bash
cd backend
uv sync
cp .env.example .env
uv run fastapi dev
```

```bash
cd frontend
uv sync
cp .env.example .env
AGRIVIBE_BACKEND_MODE=lesson2 uv run python app.py
```

## Run with Docker Compose

```bash
cp .env.example .env
docker compose up -d --build
```

The app runs at http://localhost:7860.

## Tests

```bash
cd backend && uv run pytest
cd frontend && uv run pytest
cd fieldsat && uv run pytest
```

## Live Demo

- **Demo Video (5–8 minutes):** [Watch AgriVibe Demonstration](https://drive.google.com/file/d/1Ohx2D-B3rNS7KUdwcks041qggqqnyqk9/view?usp=drive_link)
- **Deployed Application:** [Launch AgriVibe](http://13.239.22.200:7860/)
- **Source Code:** [GitHub Repository](https://github.com/IsharaUmayangana/agrivibes)


## Extension sprint: Case 2 + Case 6

This fork extends the baseline AgriVibe system with (1) bounded specialist execution and read-only tool-result caching, and (2) version-aware Pinecone knowledge retrieval. See [extension design](docs/extension.md), [evaluation evidence](docs/evaluation.md), [deployment instructions](docs/deployment.md) and [demo outline](docs/demo-script.md).

### Configuration

Place secrets in `.env` (never commit it). Mandatory: `OPENAI_API_KEY`, `PINECONE_API_KEY`, `COPERNICUS_CLIENT_ID`, `COPERNICUS_CLIENT_SECRET`, `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY`. Settings used by the extension:

| Variable | Purpose / default |
|---|---|
| `CHAT_MODEL` | Chat model; production evaluation used `openai:gpt-6.1-terra` (confirm key access) |
| `JUDGE_MODEL` | Eval judge; `openai:gpt-6.1-terra` used for latest runs |
| `SPECIALIST_TIMEOUT_S` | Positive specialist deadline; code default **8** seconds. Deployed ordinary demo has used **30** seconds; use 8 for Case 2 timeout acceptance. |
| `TOOL_CACHE_TTL_S` | Positive cache TTL, default **60** seconds |
| `PINECONE_INDEX` | Pinecone index, default `fieldoracle` |
| `PINECONE_CLOUD` / `PINECONE_REGION` | Default `aws` / `us-east-1` |
| `EMBEDDING_MODEL` / `EMBEDDING_DIMENSION` | `text-embedding-3-small` / `1536` |
| `RERANKER` | `pinecone` or `none` |
| `FIELDSAT_URL` | Internal MCP URL, `http://fieldsat:8001/mcp` in Docker Compose |
| `LANGFUSE_ENVIRONMENT` | Set to `production` on the server |
| `LANGFUSE_BASE_URL` | Langfuse deployment endpoint |
| `MODERATION` | Moderation toggle, configured `true` in deployment |
| `FRONTEND_PORT` | Published Gradio port, default `7860` |
| `EVALS_PINECONE_NAMESPACE` | **Only for isolated Case 6 evals**: `agrivibe-case6-integration` |

Some frontend settings are defined in `compose.yaml`: `AGRIVIBE_API=http://backend:8000`, `AGRIVIBE_BACKEND_MODE=lesson2`, `AGRIVIBE_TIMEOUT=180`.

### Tests and evaluation (PowerShell or Bash; from `backend/`)

```bash
uv sync --locked
uv run pytest -q
uvx ruff check src tests evals scripts
uv run python -m evals.run_evals --set smoke --runs 2 --no-langfuse --no-pinecone
uv run python -m evals.gate
```

The smoke gate is **not** a full Case 6 evaluation because it deliberately excludes Pinecone. For the Case 6 golden suite, ensure the isolated namespace contains the seeded fictional PDFs, then:

```bash
# PowerShell: $env:EVALS_PINECONE_NAMESPACE = 'agrivibe-case6-integration'
# Bash: export EVALS_PINECONE_NAMESPACE=agrivibe-case6-integration
uv run python -m evals.run_evals --set case6 --runs 3 --concurrency 1 --no-langfuse --out case6-latest.json
```

To check temporal ingestion idempotency in an **isolated** namespace: `uv run python scripts/check_case6_pinecone.py`. This test writes only to the explicitly named integration namespace; **do not use it to initialize production**. The test PDFs are synthetic and are not official agricultural guidance.

### Document ingestion and behavior

`POST /documents` accepts multipart `file`, `category`, and optional version fields `status`, `effective_from`, `effective_until` (if providing version fields, send `status` and `effective_from` together). `POST /search` exposes direct retrieval for diagnostics. Search defaults to current-only, with `include_old=true` and optional `as_of` for historical questions. Data already in Pinecone from legacy uploads may lack `status` and therefore be excluded from current-only retrieval until it is deliberately migrated; see [evaluation findings](docs/evaluation.md).

### Deployment and submission

The published service is the Gradio frontend on port 7860. Backend, FieldSat and Pinecone are **not** publicly exposed via Compose. Follow [deployment.md](docs/deployment.md). A merged PR with passing CI, a live frontend URL, and a demo video are required. Do not report unexecuted manual tests as passing.
