# Loopline Support Copilot

A RAG customer-support chatbot with escalation-first design: routine questions are resolved
by an agentic RAG pipeline grounded in your help docs; sensitive topics, explicit human
requests, rising frustration, or low-confidence answers are escalated to a human agent with
full context.

Backend: **FastAPI** (agent orchestration, retrieval, REST API). UI: **Streamlit** (customer
chat widget + agent dashboard). Database: **SQLite** via SQLAlchemy. LLM: **Anthropic Claude**
(Sonnet for answer generation/drafting, Haiku for classification). Embeddings: **Voyage AI**
(falls back to a local deterministic keyword embedding if `VOYAGE_API_KEY` is unset).

## Getting started

Requires Python 3.12+ and [uv](https://docs.astral.sh/uv/).

1. Install dependencies:
   ```bash
   uv sync --all-extras
   ```
2. Copy `.env.example` to `.env` and fill in `ANTHROPIC_API_KEY` (required) and `VOYAGE_API_KEY`
   (optional — falls back to keyword-based retrieval if unset).
3. Seed the database (creates `dev.db`, ingests `content/docs/`, and adds demo data):
   ```bash
   uv run python -m app.seed.seed
   ```
4. Run the backend API:
   ```bash
   uv run uvicorn api.main:app --reload --port 8000
   ```
5. In a second terminal, run the Streamlit UI:
   ```bash
   uv run streamlit run ui/streamlit_app.py
   ```
6. Open the Streamlit URL it prints (default `http://localhost:8501`). Try the widget at
   **pages → Widget**, or sign in to the agent dashboard at **pages → Login**.

## Auth & roles

Login issues a JWT (30-minute expiry) persisted in a browser cookie, so a page reload or a
fresh tab doesn't force you to log in again until the token actually expires. Two demo
accounts, with different authorization scopes enforced both in the API (`require_role`
dependency in `api/deps.py`) and in the Streamlit UI (buttons/forms are hidden, not just
disabled, for roles that can't use them):

| Role | Email | Password | Can do |
|---|---|---|---|
| **Agent** | `agent@loopline.dev` | `demo1234` | Escalation queue, conversations, replies, tone check, analytics, feedback |
| **Admin** | `admin@loopline.dev` | `admin1234` | Everything an Agent can, **plus** doc upload/re-ingest, doc-suggestion approve/reject, running gap scans |

## Project layout

```
app/            framework-agnostic core: db models, ingestion/retrieval, agents, services
api/            FastAPI app -- thin HTTP layer over app/
ui/             Streamlit app -- widget, login, and agent dashboard pages
content/docs/   markdown help docs ingested into the knowledge base
tests/          pytest suite (escalation logic, chunking, retrieval, regex parity)
scripts/        CLI helpers (batch ingest, doc-folder watcher)
```

`app/` has no FastAPI/Streamlit imports; the UI talks to the API exclusively over HTTP, mirroring
a normal browser-to-backend split (this keeps the per-turn `asyncio.gather` concurrency in the
orchestrator intact without forcing Streamlit into an async execution model).

## Running tests

```bash
uv run pytest
```

## Re-ingesting docs

```bash
uv run python scripts/ingest_cli.py
```
