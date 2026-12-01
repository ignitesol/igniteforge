"""SQLite schema and data helpers."""

import sqlite3
from datetime import date

SCHEMA = """
CREATE TABLE IF NOT EXISTS customers (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    email TEXT NOT NULL,
    credit_limit_cents INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS orders (
    id INTEGER PRIMARY KEY,
    customer_id INTEGER NOT NULL REFERENCES customers(id),
    status TEXT NOT NULL DEFAULT 'open',
    created_on TEXT NOT NULL,
    created_by TEXT NOT NULL,
    total_cents INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS order_lines (
    id INTEGER PRIMARY KEY,
    order_id INTEGER NOT NULL REFERENCES orders(id),
    sku TEXT NOT NULL,
    description TEXT NOT NULL,
    quantity INTEGER NOT NULL,
    unit_price_cents INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_order_lines_order ON order_lines(order_id);
"""

ORDER_STATUSES = ("open", "shipped", "cancelled")


def connect(path: str = ":memory:") -> sqlite3.Connection:
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.executescript(SCHEMA)
    return conn


def add_customer(conn, name, email, credit_limit_cents=0) -> int:
    cur = conn.execute(
        "INSERT INTO customers (name, email, credit_limit_cents) VALUES (?, ?, ?)",
        (name, email, credit_limit_cents),
    )
    return cur.lastrowid


def insert_order(conn, customer_id, lines, created_by, created_on=None) -> int:
    """Insert an order and its lines; the total is the sum of the lines."""
    created_on = created_on or date.today().isoformat()
    total = sum(line["quantity"] * line["unit_price_cents"] for line in lines)
    cur = conn.execute(
        "INSERT INTO orders (customer_id, created_on, created_by, total_cents) VALUES (?, ?, ?, ?)",
        (customer_id, created_on, created_by, total),
    )
    order_id = cur.lastrowid
    conn.executemany(
        "INSERT INTO order_lines (order_id, sku, description, quantity, unit_price_cents) "
        "VALUES (?, ?, ?, ?, ?)",
        [
            (order_id, l["sku"], l["description"], l["quantity"], l["unit_price_cents"])
            for l in lines
        ],
    )
    return order_id


def list_orders(conn, customer_id=None):
    sql = (
        "SELECT o.id, o.status, o.created_on, o.total_cents, c.name AS customer "
        "FROM orders o JOIN customers c ON c.id = o.customer_id"
    )
    params = ()
    if customer_id is not None:
        sql += " WHERE o.customer_id = ?"
        params = (customer_id,)
    return [dict(r) for r in conn.execute(sql + " ORDER BY o.id", params)]


def get_order_lines(conn, order_id):
    return [
        dict(r)
        for r in conn.execute(
            "SELECT sku, description, quantity, unit_price_cents FROM order_lines "
            "WHERE order_id = ? ORDER BY id",
            (order_id,),
        )
    ]
