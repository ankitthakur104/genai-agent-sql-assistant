import pytest
from fastapi.testclient import TestClient

from app import llm
from app.sql_safety import UnsafeSQLError, assert_safe_select
from main import app

# Using the context-manager form runs FastAPI's startup event (DB init),
# same as `with TestClient(app) as client` — plain TestClient(app) does not.
client = TestClient(app)
with client:
    pass


def test_health():
    res = client.get("/health")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "online"
    assert body["db"] == "sqlite"


def test_schema_is_real_and_introspected():
    res = client.get("/schema")
    assert res.status_code == 200
    tables = res.json()["tables"]
    assert set(tables.keys()) == {"customers", "products", "orders", "order_items"}
    customer_cols = {c["name"] for c in tables["customers"]}
    assert {"id", "name", "email", "country", "signup_date"} <= customer_cols


@pytest.mark.parametrize("bad_sql", [
    "DROP TABLE customers;",
    "DELETE FROM customers;",
    "SELECT * FROM customers; DROP TABLE customers;",
    "INSERT INTO customers VALUES (99, 'x', 'x', 'x', 'x');",
    "UPDATE customers SET name = 'x';",
])
def test_unsafe_sql_is_rejected(bad_sql):
    with pytest.raises(UnsafeSQLError):
        assert_safe_select(bad_sql)


def test_safe_select_passes_through():
    sql = "SELECT id, name FROM customers WHERE country = 'India';"
    assert assert_safe_select(sql) == "SELECT id, name FROM customers WHERE country = 'India'"


@pytest.mark.skipif(not llm.is_reachable(), reason="Ollama not reachable")
def test_query_endpoint_executes_real_sql():
    res = client.post("/query", json={"question": "List all customers from India"})
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["sql"].strip().upper().startswith(("SELECT", "WITH"))
    assert body["row_count"] == len(body["rows"])
    assert "name" in body["columns"] or len(body["columns"]) > 0


def test_query_endpoint_rejects_empty_question():
    res = client.post("/query", json={"question": "   "})
    assert res.status_code == 400
