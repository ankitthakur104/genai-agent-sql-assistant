"""Schema-aware, read-only natural-language-to-SQL API."""

from __future__ import annotations

import os
import re
from contextlib import asynccontextmanager
from typing import Annotated, Literal

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from groq import AsyncGroq
from pydantic import BaseModel, Field


MAX_SCHEMA_TABLES = 20
MAX_COLUMNS_PER_TABLE = 50
SQL_START = re.compile(r"^\s*(SELECT|WITH)\b", re.IGNORECASE)
BLOCKED_KEYWORDS = re.compile(r"\b(INSERT|UPDATE|DELETE|DROP|ALTER|CREATE|GRANT|REVOKE|TRUNCATE|EXEC)\b", re.IGNORECASE)


class Column(BaseModel):
    name: Annotated[str, Field(pattern=r"^[A-Za-z_][A-Za-z0-9_]*$", max_length=64)]
    type: Literal["text", "integer", "numeric", "date", "timestamp", "boolean"]


class Schema(BaseModel):
    tables: dict[str, list[Column]]


class QueryRequest(BaseModel):
    question: Annotated[str, Field(min_length=3, max_length=1_000)]
    schema_: Schema = Field(alias="schema")


class QueryResponse(BaseModel):
    sql: str
    intent: Literal["select", "aggregate", "join", "filter"]
    explanation: str
    used_fallback: bool
    warnings: list[str]


client: AsyncGroq | None = None


def schema_context(schema: Schema) -> str:
    if not schema.tables or len(schema.tables) > MAX_SCHEMA_TABLES:
        raise HTTPException(422, f"Provide between 1 and {MAX_SCHEMA_TABLES} tables.")
    lines: list[str] = []
    for table, columns in schema.tables.items():
        if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", table) or len(columns) > MAX_COLUMNS_PER_TABLE:
            raise HTTPException(422, "Schema contains an invalid table or too many columns.")
        lines.append(f"{table}({', '.join(f'{column.name} {column.type}' for column in columns)})")
    return "\n".join(lines)


def classify(question: str) -> Literal["select", "aggregate", "join", "filter"]:
    text = question.lower()
    if any(term in text for term in ("count", "total", "average", "sum", "how many")):
        return "aggregate"
    if any(term in text for term in ("join", "with their", "along with")):
        return "join"
    if any(term in text for term in ("where", "after", "before", "greater", "less", "only")):
        return "filter"
    return "select"


def fallback_sql(question: str, schema: Schema) -> str:
    table = next(iter(schema.tables))
    columns = schema.tables[table]
    names = {column.name.lower(): column.name for column in columns}
    intent = classify(question)
    if intent == "aggregate":
        return f"SELECT COUNT(*) AS record_count\nFROM {table};"
    selected = [name for key, name in names.items() if key in question.lower()]
    return f"SELECT {', '.join(selected or ['*'])}\nFROM {table}\nLIMIT 100;"


def validate_sql(sql: str, schema: Schema) -> list[str]:
    normalized = sql.strip().rstrip(";")
    if not SQL_START.match(normalized) or BLOCKED_KEYWORDS.search(normalized):
        raise HTTPException(422, "Only one read-only SELECT or WITH query is allowed.")
    if ";" in normalized:
        raise HTTPException(422, "Multiple SQL statements are not allowed.")
    table_names = set(schema.tables)
    mentioned = {token for token in re.findall(r"\b[A-Za-z_][A-Za-z0-9_]*\b", normalized) if token in table_names}
    if not mentioned:
        raise HTTPException(422, "The query does not reference a supplied schema table.")
    return ["The generated statement is read-only and is not executed by this demo."]


async def generate(question: str, context: str) -> str:
    if client is None:
        return ""
    response = await client.chat.completions.create(
        model=os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile"),
        temperature=0,
        max_tokens=300,
        messages=[
            {"role": "system", "content": "Generate exactly one safe SQL SELECT or WITH statement. Use only the supplied schema. Do not use markdown or explanations."},
            {"role": "user", "content": f"Schema:\n{context}\n\nQuestion: {question}"},
        ],
    )
    return (response.choices[0].message.content or "").strip()


@asynccontextmanager
async def lifespan(_: FastAPI):
    global client
    client = AsyncGroq(api_key=os.environ["GROQ_API_KEY"]) if os.getenv("GROQ_API_KEY") else None
    yield
    if client:
        await client.close()


app = FastAPI(title="SchemaPilot API", version="2.0.0", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=os.getenv("CORS_ORIGINS", "*").split(","), allow_methods=["GET", "POST"], allow_headers=["Content-Type"])


@app.post("/api/query", response_model=QueryResponse)
async def query(payload: QueryRequest) -> QueryResponse:
    context = schema_context(payload.schema_)
    sql = await generate(payload.question.strip(), context)
    used_fallback = not sql
    if used_fallback:
        sql = fallback_sql(payload.question, payload.schema_)
    warnings = validate_sql(sql, payload.schema_)
    intent = classify(payload.question)
    return QueryResponse(sql=sql.rstrip(";") + ";", intent=intent, explanation=f"Generated a {intent} query from the supplied schema.", used_fallback=used_fallback, warnings=warnings)


@app.get("/api/health")
async def health() -> dict[str, object]:
    return {"status": "online", "llm_configured": client is not None, "model": os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")}
