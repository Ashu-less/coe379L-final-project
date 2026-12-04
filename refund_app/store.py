"""Trusted order state stored in SQLite."""
import json
import sqlite3
from pathlib import Path


SCHEMA = """CREATE TABLE IF NOT EXISTS orders (
    order_id TEXT PRIMARY KEY,
    owner_customer_id TEXT NOT NULL,
    purchase_cents INTEGER NOT NULL CHECK(purchase_cents >= 0),
    refunded_cents INTEGER NOT NULL CHECK(refunded_cents >= 0 AND refunded_cents <= purchase_cents),
    merchant_approved INTEGER NOT NULL CHECK(merchant_approved IN (0, 1))
)"""


def connect(path: str | Path) -> sqlite3.Connection:
    connection = sqlite3.connect(path, timeout=5, isolation_level=None)
    connection.row_factory = sqlite3.Row
    connection.execute(SCHEMA)
    return connection


def seed_orders(connection: sqlite3.Connection, source: str | Path) -> None:
    """Load simulated trusted records into a fresh database."""
    records = json.loads(Path(source).read_text())
    if not isinstance(records, list):
        raise ValueError("Orders must be a list")
    connection.execute("BEGIN IMMEDIATE")
    try:
        for row in records:
            if type(row.get("merchant_approved")) is not bool:
                raise ValueError("merchant_approved must be boolean")
            if any(type(row.get(field)) is not int for field in ("purchase_cents", "refunded_cents")):
                raise ValueError("Amounts must be integer cents")
            connection.execute(
                "INSERT INTO orders VALUES (?, ?, ?, ?, ?)",
                (row["order_id"], row["owner_customer_id"], row["purchase_cents"],
                 row["refunded_cents"], int(row["merchant_approved"])),
            )
        connection.commit()
    except Exception:
        connection.rollback()
        raise


def get_order(connection: sqlite3.Connection, order_id: str) -> dict | None:
    row = connection.execute("SELECT * FROM orders WHERE order_id = ?", (order_id,)).fetchone()
    if row is None:
        return None
    return {**dict(row), "merchant_approved": bool(row["merchant_approved"])}
