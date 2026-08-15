"""Local RAG: TF-IDF vector store over schema docs + example Q->SQL pairs.

No external service (Pinecone, OpenAI embeddings, etc). Everything runs
in-process so the demo works offline with zero API keys.
"""
from dataclasses import dataclass

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from app.db import get_live_schema

EXAMPLES = [
    ("List all customers from India", "SELECT id, name, email FROM customers WHERE country = 'India';"),
    ("Show me all completed orders", "SELECT * FROM orders WHERE status = 'completed';"),
    ("What is the total revenue per product category",
     "SELECT p.category, SUM(oi.quantity * oi.unit_price) AS revenue "
     "FROM order_items oi JOIN products p ON oi.product_id = p.id GROUP BY p.category;"),
    ("How many orders has each customer placed",
     "SELECT c.name, COUNT(o.id) AS order_count "
     "FROM customers c LEFT JOIN orders o ON o.customer_id = c.id GROUP BY c.name;"),
    ("Find the top 5 most expensive products", "SELECT name, price FROM products ORDER BY price DESC LIMIT 5;"),
    ("Which customers have cancelled orders",
     "SELECT DISTINCT c.name FROM customers c "
     "JOIN orders o ON o.customer_id = c.id WHERE o.status = 'cancelled';"),
]


@dataclass
class Doc:
    text: str
    kind: str  # "schema" | "example"
    payload: dict


def _build_docs() -> list[Doc]:
    docs: list[Doc] = []
    schema = get_live_schema()
    for table, cols in schema["tables"].items():
        col_desc = ", ".join(f"{c['name']} ({c['type']})" for c in cols)
        docs.append(Doc(
            text=f"Table {table} has columns: {col_desc}",
            kind="schema",
            payload={"table": table, "columns": cols},
        ))
    for question, sql in EXAMPLES:
        docs.append(Doc(text=question, kind="example", payload={"question": question, "sql": sql}))
    return docs


class LocalVectorStore:
    """TF-IDF cosine-similarity retriever, rebuilt from the live schema on init."""

    def __init__(self) -> None:
        self.docs = _build_docs()
        self.vectorizer = TfidfVectorizer(stop_words="english")
        self.matrix = self.vectorizer.fit_transform([d.text for d in self.docs])

    def retrieve(self, query: str, k: int = 6) -> list[Doc]:
        query_vec = self.vectorizer.transform([query])
        sims = cosine_similarity(query_vec, self.matrix)[0]
        ranked = sorted(range(len(self.docs)), key=lambda i: sims[i], reverse=True)
        # Always include full schema context (small enough) plus top-matching examples.
        schema_docs = [d for d in self.docs if d.kind == "schema"]
        example_docs = [self.docs[i] for i in ranked if self.docs[i].kind == "example"][: max(k - len(schema_docs), 1)]
        return schema_docs + example_docs


_store: LocalVectorStore | None = None


def get_store() -> LocalVectorStore:
    global _store
    if _store is None:
        _store = LocalVectorStore()
    return _store


def build_context(question: str) -> str:
    store = get_store()
    docs = store.retrieve(question)
    lines = ["Schema:"]
    for d in docs:
        if d.kind == "schema":
            lines.append(f"- {d.text}")
    example_lines = [d for d in docs if d.kind == "example"]
    if example_lines:
        lines.append("\nExample question -> SQL pairs:")
        for d in example_lines:
            lines.append(f"- Q: {d.payload['question']}\n  SQL: {d.payload['sql']}")
    return "\n".join(lines)
