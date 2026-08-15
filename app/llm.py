import os
import re

import requests

OLLAMA_HOST = os.getenv("OLLAMA_HOST", "http://127.0.0.1:11434")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "qwen2.5:0.5b")

SQL_SYSTEM_PROMPT = """You are an expert SQLite query generator.
Use ONLY the schema and examples given. Return ONLY the SQL query \
in a single statement, no explanation, no markdown fences."""

INTENT_LABELS = ["SELECT", "AGGREGATE", "JOIN", "FILTER", "UNKNOWN"]


class LLMUnavailableError(RuntimeError):
    pass


def _generate(prompt: str, system: str = "") -> str:
    try:
        resp = requests.post(
            f"{OLLAMA_HOST}/api/generate",
            json={
                "model": OLLAMA_MODEL,
                "prompt": prompt,
                "system": system,
                "stream": False,
                "options": {"temperature": 0},
            },
            timeout=30,
        )
        resp.raise_for_status()
    except requests.RequestException as exc:
        raise LLMUnavailableError(f"Could not reach Ollama at {OLLAMA_HOST}: {exc}") from exc
    return resp.json()["response"]


def is_reachable() -> bool:
    try:
        resp = requests.get(f"{OLLAMA_HOST}/api/version", timeout=3)
        return resp.ok
    except requests.RequestException:
        return False


def generate_sql(question: str, schema_context: str) -> str:
    prompt = f"""{schema_context}

Question: {question}

SQL Query:"""
    raw = _generate(prompt, system=SQL_SYSTEM_PROMPT)
    return _strip_sql(raw)


def classify_intent(question: str) -> str:
    prompt = (
        f"Classify this database question into exactly one label: {', '.join(INTENT_LABELS)}.\n"
        f"Question: {question}\nLabel:"
    )
    raw = _generate(prompt).strip().upper()
    for label in INTENT_LABELS:
        if label in raw:
            return label
    return "UNKNOWN"


def _strip_sql(raw: str) -> str:
    text = raw.strip()
    fence = re.search(r"```(?:sql)?\s*(.*?)```", text, re.DOTALL | re.IGNORECASE)
    if fence:
        text = fence.group(1).strip()
    # Take everything up to the first semicolon-terminated statement, if present.
    if ";" in text:
        text = text.split(";")[0] + ";"
    return text.strip()
