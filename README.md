# GenAI Agent-Based SQL Assistant

A Natural Language → SQL system built by Ankit Kumar. Converts plain-English
questions into SQL, executes them against a real database, and returns the
actual results — no external API keys required.

## What's real here

- **Real backend**: FastAPI app that generates SQL and *executes* it against
  a real SQLite database (seeded with a small e-commerce dataset: customers,
  products, orders, order_items).
- **Real local RAG**: a TF-IDF vector store built from the live, introspected
  schema plus a handful of example question→SQL pairs, retrieved per-query
  and injected into the prompt as context.
- **Real local LLM**: SQL generation and intent classification run against
  [Ollama](https://ollama.com) (`qwen2.5:0.5b` by default) — fully offline,
  no OpenAI/Pinecone account needed.
- **Guardrails**: generated SQL is rejected unless it's a single read-only
  `SELECT`/`WITH` statement (regex + keyword denylist), and the DB connection
  itself is opened read-only at the SQLite level as a second layer of defense.

## Architecture

```
User Question
  → Intent classifier (local LLM)
  → Schema + example retrieval (local TF-IDF RAG, over the live DB schema)
  → SQL generation (local LLM, schema-grounded prompt)
  → Safety check (single SELECT/WITH only, no write/DDL keywords)
  → Execution against a read-only SQLite connection
  → Real rows + columns returned to the caller
```

## Tech stack

Python · FastAPI · SQLite · scikit-learn (TF-IDF) · Ollama (local LLM)

## Setup

```bash
# 1. Install Ollama (https://ollama.com) and pull a small model
ollama pull qwen2.5:0.5b
ollama serve   # if not already running

# 2. Install Python deps
pip install -r requirements.txt

# 3. Configure (defaults already match the Ollama setup above)
cp .env.example .env

# 4. Run — the SQLite DB is auto-created and seeded on first startup
uvicorn main:app --reload
```

Then open http://localhost:8000 for the interactive UI, or call the API
directly:

```bash
curl -X POST http://localhost:8000/query \
  -H "Content-Type: application/json" \
  -d '{"question": "What is the total revenue per product category"}'
```

## API

| Endpoint | Method | Description |
|---|---|---|
| `/query` | POST | `{"question": "..."}` → generated SQL, intent, confidence, and real query results |
| `/schema` | GET | Live schema introspected from the SQLite DB |
| `/health` | GET | Backend + Ollama reachability status |

## Tests

```bash
pytest
```

Covers SQL-safety rejection cases (DROP/DELETE/UPDATE/multi-statement),
schema introspection, and (when Ollama is reachable) an end-to-end
question → real SQL → real rows round trip.

## Note on `docs/index.html`

That page is a static GitHub Pages preview with **scripted, canned
responses** — GitHub Pages is static hosting and can't reach a local
backend. It exists for a quick visual impression only. The instructions
above run the actual working system.

## Contact

**Ankit Kumar** · ankitthakur104@gmail.com · [GitHub](https://github.com/ankitthakur104)
