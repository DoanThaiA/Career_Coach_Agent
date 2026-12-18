# Career Coach Agent

A multi-agent AI system built with FastAPI, LangGraph and Cohere that:

- **Parses** CVs and Job Descriptions (PDF / DOCX / TXT) into structured data (async, via Celery).
- **Evaluates** how well a CV matches a JD: rule-based skill / experience / education scores plus LLM qualitative feedback.
- **Runs mock interviews**: an agent plans topics from a CV↔JD gap analysis, asks questions, probes with follow-ups, scores each topic and writes a final report.

## Architecture

```text
Browser / MCP client
        │
        ▼
FastAPI (src/api) ──► Interview service ──► LangGraph interview agent ──► Cohere
        │           └► Evaluation service ─► LangGraph evaluation agent ─► Cohere
        │
        ├──► MongoDB (parsed CVs / JDs)
        └──► RabbitMQ ──► Celery worker (worker/) ──► extract text ► LLM parse ► MongoDB
                              └── results in Redis
```

```text
src/
├── api/                 # FastAPI app, routes, request/response schemas, error handlers, SSE
├── agents/
│   ├── evaluation_agent/  # graph, nodes (score_skills/experience/education, feedback), service
│   └── interview_agent/   # graph, nodes (plan, question, evidence, scoring, follow-up, report), service
├── core/                # settings, logging, exceptions, LLM factories + structured output, tracing
├── database/            # MongoDB client + repositories
├── schemas/             # CVInformation / JDRequirements (pydantic)
├── services/            # text extraction, CV/JD parsing prompts
└── mcp_server.py        # MCP tools for the interview agent
worker/                  # Celery app and document-processing tasks
static/                  # Test dashboard UI
tests/                   # pytest suite (LLM calls are stubbed)
```

## Getting started

### 1. Configuration

```bash
cp .env.example .env   # then set COHERE_API_KEY (and Langfuse keys if you want tracing)
```

All settings are documented in [.env.example](.env.example) and [src/core/config.py](src/core/config.py).

### 2. Infrastructure

```bash
docker compose up -d                 # MongoDB, Redis, RabbitMQ, Langfuse stack
```

### 3. Run locally

```bash
uv sync
uv run python main.py                                          # API on http://localhost:8000
uv run celery -A worker.celery_app worker --loglevel=info      # document worker
```

On Windows, start the worker with `--pool=solo`.

- Dashboard: http://localhost:8000
- API docs: http://localhost:8000/docs
- Health: http://localhost:8000/health

### 4. Run everything in Docker

```bash
docker compose --profile app up -d --build
```

### MCP server

```bash
uv run python -m src.mcp_server
```

## Development

```bash
uv sync --dev
uv run pytest
uv run ruff check . && uv run ruff format --check .
```

## Production notes

- Set `ENVIRONMENT=production` (hides internal error details, disables auto-reload) and restrict `CORS_ORIGINS`.
- **Interview sessions are kept in memory** (LangGraph `MemorySaver`): they are lost on restart and
  are not shared between processes. Run the API with a single worker, or plug a persistent checkpointer
  (e.g. Redis / MongoDB) into `build_interview_graph(checkpointer=...)` in
  [src/agents/interview_agent/graph.py](src/agents/interview_agent/graph.py).
- The API has no authentication; put it behind an auth gateway before exposing it publicly.
- Uploaded files are stored in `UPLOAD_DIR`, which the API and the worker must share.
