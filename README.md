# SchemaPilot

SchemaPilot is a small natural-language-to-SQL application built to demonstrate the engineering controls around LLM-assisted query authoring. It accepts a user-provided schema, produces one **read-only** query, and never connects to or executes against a database.

## Design decisions

- The API accepts an explicit, bounded schema rather than database credentials.
- Generated SQL is limited to one `SELECT` or `WITH` statement; write operations and multi-statement requests are rejected.
- Groq (`llama-3.3-70b-versatile`) is used when `GROQ_API_KEY` is configured.
- A deterministic offline fallback keeps the demo usable without an LLM key and is visibly identified in the interface.

## Run locally

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
uvicorn main:app --reload
```

Open `docs/index.html` through a local static server and set `window.SCHEMAPILOT_API_URL = "http://localhost:8000"` before the page script when the frontend and API use different origins.

## API

`POST /api/query`

```json
{
  "question": "How many orders are in the dataset?",
  "schema": {"tables": {"orders": [{"name": "id", "type": "integer"}]}}
}
```

The response includes SQL, a high-level query intent, warnings, and whether the LLM fallback was used.

## Deployment

`vercel.json` exposes the static interface at `/` and the FastAPI application at `/api/*`. Add `GROQ_API_KEY` in the Vercel project’s environment variables; never commit it to the repository.
