import os
import sqlite3
from contextlib import contextmanager

DB_PATH = os.getenv("DB_PATH", os.path.join(os.path.dirname(os.path.dirname(__file__)), "data", "app.db"))

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS customers (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    email TEXT NOT NULL,
    country TEXT NOT NULL,
    signup_date TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS products (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    category TEXT NOT NULL,
    price REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS orders (
    id INTEGER PRIMARY KEY,
    customer_id INTEGER NOT NULL REFERENCES customers(id),
    order_date TEXT NOT NULL,
    status TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS order_items (
    id INTEGER PRIMARY KEY,
    order_id INTEGER NOT NULL REFERENCES orders(id),
    product_id INTEGER NOT NULL REFERENCES products(id),
    quantity INTEGER NOT NULL,
    unit_price REAL NOT NULL
);
"""

CUSTOMERS = [
    (1, "Aditi Sharma", "aditi.sharma@example.com", "India", "2023-01-14"),
    (2, "Rahul Verma", "rahul.verma@example.com", "India", "2023-02-02"),
    (3, "Emily Clark", "emily.clark@example.com", "USA", "2023-01-20"),
    (4, "Michael Brown", "michael.brown@example.com", "USA", "2023-03-11"),
    (5, "Sophie Turner", "sophie.turner@example.com", "UK", "2023-02-18"),
    (6, "James Wilson", "james.wilson@example.com", "UK", "2023-04-05"),
    (7, "Lukas Meyer", "lukas.meyer@example.com", "Germany", "2023-03-22"),
    (8, "Hannah Fischer", "hannah.fischer@example.com", "Germany", "2023-05-09"),
    (9, "Liam Tremblay", "liam.tremblay@example.com", "Canada", "2023-02-27"),
    (10, "Olivia Roy", "olivia.roy@example.com", "Canada", "2023-06-01"),
    (11, "Priya Nair", "priya.nair@example.com", "India", "2023-04-19"),
    (12, "Daniel Kim", "daniel.kim@example.com", "USA", "2023-05-30"),
]

PRODUCTS = [
    (1, "Wireless Mouse", "Electronics", 19.99),
    (2, "Mechanical Keyboard", "Electronics", 79.99),
    (3, "USB-C Hub", "Electronics", 34.50),
    (4, "The Pragmatic Programmer", "Books", 29.95),
    (5, "Clean Code", "Books", 27.50),
    (6, "Cotton T-Shirt", "Clothing", 14.99),
    (7, "Denim Jacket", "Clothing", 59.99),
    (8, "Ceramic Mug Set", "Home", 22.00),
    (9, "Desk Lamp", "Home", 39.99),
    (10, "Noise Cancelling Headphones", "Electronics", 129.99),
]

ORDERS = [
    (1, 1, "2023-06-01", "completed"),
    (2, 2, "2023-06-03", "completed"),
    (3, 3, "2023-06-05", "pending"),
    (4, 4, "2023-06-07", "completed"),
    (5, 5, "2023-06-10", "cancelled"),
    (6, 6, "2023-06-12", "completed"),
    (7, 7, "2023-06-15", "completed"),
    (8, 8, "2023-06-18", "pending"),
    (9, 9, "2023-06-20", "completed"),
    (10, 10, "2023-06-22", "completed"),
    (11, 1, "2023-07-01", "completed"),
    (12, 3, "2023-07-03", "completed"),
    (13, 11, "2023-07-05", "cancelled"),
    (14, 12, "2023-07-08", "completed"),
    (15, 2, "2023-07-10", "pending"),
    (16, 5, "2023-07-12", "completed"),
    (17, 9, "2023-07-15", "completed"),
    (18, 4, "2023-07-18", "completed"),
    (19, 6, "2023-07-20", "completed"),
    (20, 8, "2023-07-22", "completed"),
]

ORDER_ITEMS = [
    (1, 1, 1, 2, 19.99), (2, 1, 3, 1, 34.50),
    (3, 2, 4, 1, 29.95), (4, 2, 5, 1, 27.50),
    (5, 3, 10, 1, 129.99),
    (6, 4, 2, 1, 79.99), (7, 4, 1, 1, 19.99),
    (8, 5, 7, 1, 59.99),
    (9, 6, 6, 3, 14.99),
    (10, 7, 8, 2, 22.00),
    (11, 8, 9, 1, 39.99),
    (12, 9, 10, 1, 129.99), (13, 9, 3, 1, 34.50),
    (14, 10, 6, 2, 14.99),
    (15, 11, 2, 1, 79.99),
    (16, 12, 4, 2, 29.95),
    (17, 13, 7, 1, 59.99),
    (18, 14, 1, 3, 19.99),
    (19, 15, 5, 1, 27.50),
    (20, 16, 10, 1, 129.99),
    (21, 17, 9, 2, 39.99),
    (22, 18, 2, 1, 79.99),
    (23, 19, 6, 1, 14.99),
    (24, 20, 8, 3, 22.00),
]


def init_db() -> None:
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    try:
        conn.executescript(SCHEMA_SQL)
        cur = conn.execute("SELECT COUNT(*) FROM customers")
        if cur.fetchone()[0] == 0:
            conn.executemany("INSERT INTO customers VALUES (?, ?, ?, ?, ?)", CUSTOMERS)
            conn.executemany("INSERT INTO products VALUES (?, ?, ?, ?)", PRODUCTS)
            conn.executemany("INSERT INTO orders VALUES (?, ?, ?, ?)", ORDERS)
            conn.executemany("INSERT INTO order_items VALUES (?, ?, ?, ?, ?)", ORDER_ITEMS)
        conn.commit()
    finally:
        conn.close()


@contextmanager
def read_only_connection():
    """Read-only connection: writes fail at the SQLite level, not just via app-level checks."""
    uri = f"file:{DB_PATH}?mode=ro"
    conn = sqlite3.connect(uri, uri=True)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
    finally:
        conn.close()


def get_live_schema() -> dict:
    """Introspect the real schema from SQLite (not a hand-typed fake)."""
    with read_only_connection() as conn:
        tables = {}
        for row in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
        ):
            table = row["name"]
            cols = conn.execute(f"PRAGMA table_info({table})").fetchall()
            tables[table] = [{"name": c["name"], "type": c["type"]} for c in cols]
        return {"tables": tables}
