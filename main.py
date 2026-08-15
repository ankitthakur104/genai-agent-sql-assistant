"""
GenAI Agent-Based SQL Assistant
Multi-agent NL-to-SQL system with a local RAG pipeline and SQL guardrails,
running against a real SQLite database with a local (Ollama) LLM.
"""
import time
from contextlib import asynccontextmanager

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from app import llm
from app.db import get_live_schema, init_db, read_only_connection
from app.rag import build_context
from app.sql_safety import UnsafeSQLError, assert_safe_select

load_dotenv()


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    yield


app = FastAPI(title="GenAI SQL Assistant", version="2.0.0", lifespan=lifespan)
app.mount("/static", StaticFiles(directory="static"), name="static")


class QueryRequest(BaseModel):
    question: str


class QueryResponse(BaseModel):
    sql: str
    intent: str
    confidence: float
    columns: list[str]
    rows: list[dict]
    row_count: int
    latency_ms: int


def _confidence(sql: str, schema: dict) -> float:
    tables = list(schema["tables"].keys())
    mentioned = [t for t in tables if t.lower() in sql.lower()]
    return round(len(mentioned) / max(len(tables), 1), 2)


@app.post("/query", response_model=QueryResponse)
def generate_and_run_sql(request: QueryRequest):
    if not request.question.strip():
        raise HTTPException(status_code=400, detail="question must not be empty")

    start = time.perf_counter()
    schema = get_live_schema()
    schema_context = build_context(request.question)

    try:
        intent = llm.classify_intent(request.question)
        raw_sql = llm.generate_sql(request.question, schema_context)
    except llm.LLMUnavailableError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc

    try:
        safe_sql = assert_safe_select(raw_sql)
    except UnsafeSQLError as exc:
        raise HTTPException(status_code=422, detail=f"Generated SQL failed safety check: {exc}") from exc

    try:
        with read_only_connection() as conn:
            cursor = conn.execute(safe_sql)
            columns = [d[0] for d in cursor.description] if cursor.description else []
            rows = [dict(row) for row in cursor.fetchmany(200)]
    except Exception as exc:  # sqlite3.Error and friends
        raise HTTPException(status_code=422, detail=f"SQL execution failed: {exc}") from exc

    latency_ms = int((time.perf_counter() - start) * 1000)
    return QueryResponse(
        sql=safe_sql,
        intent=intent,
        confidence=_confidence(safe_sql, schema),
        columns=columns,
        rows=rows,
        row_count=len(rows),
        latency_ms=latency_ms,
    )


@app.get("/schema")
def schema():
    return get_live_schema()


@app.get("/health")
def health():
    return {
        "status": "online",
        "db": "sqlite",
        "llm": llm.OLLAMA_MODEL,
        "llm_reachable": llm.is_reachable(),
    }


@app.get("/")
def index():
    return FileResponse("static/index.html")


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8000)
