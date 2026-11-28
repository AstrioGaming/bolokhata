"""SQLite persistence layer for BoloKhata voice-first kirana ledger."""

from __future__ import annotations

import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

DEFAULT_DB_PATH = "data/bolokhata.db"


def get_db_path() -> str:
    """Return configured SQLite database path and ensure parent directory exists."""
    db_path = os.getenv("BOLOKHATA_DB_PATH", DEFAULT_DB_PATH)
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    return db_path


@contextmanager
def get_connection() -> Iterator[sqlite3.Connection]:
    """Yield a SQLite connection with row factory and foreign keys enabled."""
    conn = sqlite3.connect(get_db_path())
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db(seed: bool = True) -> None:
    """Create tables if missing and optionally seed sample kirana data."""
    with get_connection() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS customers (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL UNIQUE COLLATE NOCASE,
                phone TEXT DEFAULT '',
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS transactions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                customer_id INTEGER,
                customer_name TEXT NOT NULL,
                tx_type TEXT NOT NULL CHECK(tx_type IN ('udhar', 'jama', 'cash_sale', 'upi_sale')),
                amount REAL NOT NULL CHECK(amount > 0),
                items TEXT DEFAULT '',
                raw_transcript TEXT DEFAULT '',
                source TEXT DEFAULT 'voice',
                created_at TEXT NOT NULL,
                FOREIGN KEY (customer_id) REFERENCES customers(id) ON DELETE SET NULL
            );
            """
        )

        if seed:
            count = conn.execute("SELECT COUNT(*) FROM transactions").fetchone()[0]
            if count == 0:
                _seed_sample_data(conn)


def _seed_sample_data(conn: sqlite3.Connection) -> None:
    """Populate realistic initial kirana ledger entries for first-time demo."""
    now = datetime.now(timezone.utc).isoformat()
    sample_customers = [
        ("Ramesh", "+91 98765 43210"),
        ("Suresh", "+91 98111 22334"),
        ("Priya", "+91 99220 11445"),
        ("Sunita", "+91 97654 32109"),
    ]
    customer_ids: dict[str, int] = {}
    for name, phone in sample_customers:
        cur = conn.execute(
            "INSERT INTO customers (name, phone, created_at) VALUES (?, ?, ?)",
            (name, phone, now),
        )
        customer_ids[name] = int(cur.lastrowid)

    sample_txs = [
        (customer_ids["Ramesh"], "Ramesh", "udhar", 400.0, "Atta 5kg, Dal 2kg", "Ramesh ko 400 rupaye udhar likho", "seed"),
        (customer_ids["Suresh"], "Suresh", "udhar", 320.0, "Tel 1L, Chai patti", "Suresh ke khate mein 320 likho", "seed"),
        (customer_ids["Suresh"], "Suresh", "jama", 120.0, "Partial payment", "Suresh ne 120 rupaye diye", "seed"),
        (customer_ids["Priya"], "Priya", "udhar", 150.0, "Milk, Bread, Eggs", "Priya 150 credit", "seed"),
        (None, "Walk-in Customer", "upi_sale", 280.0, "2kg Chawal, 1kg Cheeni", "280 rupaye UPI sale", "seed"),
        (None, "Walk-in Customer", "cash_sale", 190.0, "Biscuits, Soap, Maggi", "190 cash sale", "seed"),
    ]
    for cid, cname, tx_type, amount, items, transcript, source in sample_txs:
        conn.execute(
            """
            INSERT INTO transactions
            (customer_id, customer_name, tx_type, amount, items, raw_transcript, source, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (cid, cname, tx_type, amount, items, transcript, source, now),
        )


def get_or_create_customer(conn: sqlite3.Connection, name: str, phone: str = "") -> int:
    """Fetch existing customer id (case-insensitive) or create a new customer."""
    clean_name = name.strip().title()
    row = conn.execute(
        "SELECT id FROM customers WHERE name = ? COLLATE NOCASE", (clean_name,)
    ).fetchone()
    if row:
        return int(row["id"])
    now = datetime.now(timezone.utc).isoformat()
    cur = conn.execute(
        "INSERT INTO customers (name, phone, created_at) VALUES (?, ?, ?)",
        (clean_name, phone, now),
    )
    return int(cur.lastrowid)


def record_transaction(
    tx_type: str,
    amount: float,
    customer_name: str = "Walk-in Customer",
    items: str = "",
    raw_transcript: str = "",
    source: str = "voice",
) -> dict[str, Any]:
    """Insert a transaction and return the created record plus updated customer balance."""
    now = datetime.now(timezone.utc).isoformat()
    clean_customer = customer_name.strip().title() if customer_name.strip() else "Walk-in Customer"

    with get_connection() as conn:
        customer_id: int | None = None
        if tx_type in ("udhar", "jama") and clean_customer.lower() != "walk-in customer":
            customer_id = get_or_create_customer(conn, clean_customer)

        cur = conn.execute(
            """
            INSERT INTO transactions
            (customer_id, customer_name, tx_type, amount, items, raw_transcript, source, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (customer_id, clean_customer, tx_type, float(amount), items, raw_transcript, source, now),
        )
        tx_id = int(cur.lastrowid)

        balance = 0.0
        if customer_id is not None:
            balance = _compute_customer_balance(conn, customer_id)

    return {
        "id": tx_id,
        "customer_id": customer_id,
        "customer_name": clean_customer,
        "tx_type": tx_type,
        "amount": float(amount),
        "items": items,
        "raw_transcript": raw_transcript,
        "source": source,
        "created_at": now,
        "customer_balance": balance,
    }


def _compute_customer_balance(conn: sqlite3.Connection, customer_id: int) -> float:
    """Compute net udhar owed by a customer (udhar - jama)."""
    row = conn.execute(
        """
        SELECT
            COALESCE(SUM(CASE WHEN tx_type = 'udhar' THEN amount ELSE 0 END), 0) -
            COALESCE(SUM(CASE WHEN tx_type = 'jama' THEN amount ELSE 0 END), 0) AS balance
        FROM transactions
        WHERE customer_id = ?
        """,
        (customer_id,),
    ).fetchone()
    return float(row["balance"]) if row else 0.0


def get_customer_balance_by_name(name: str) -> dict[str, Any] | None:
    """Return customer summary and balance by name (case-insensitive)."""
    clean_name = name.strip()
    with get_connection() as conn:
        row = conn.execute(
            "SELECT id, name, phone FROM customers WHERE name = ? COLLATE NOCASE",
            (clean_name,),
        ).fetchone()
        if not row:
            return None
        balance = _compute_customer_balance(conn, int(row["id"]))
        return {
            "id": int(row["id"]),
            "name": row["name"],
            "phone": row["phone"],
            "balance": balance,
        }


def list_customers_with_balances() -> list[dict[str, Any]]:
    """Return all customers with their net udhar balance and transaction count."""
    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT
                c.id,
                c.name,
                c.phone,
                COALESCE(SUM(CASE WHEN t.tx_type = 'udhar' THEN t.amount ELSE 0 END), 0) AS total_udhar,
                COALESCE(SUM(CASE WHEN t.tx_type = 'jama' THEN t.amount ELSE 0 END), 0) AS total_jama,
                COALESCE(SUM(CASE WHEN t.tx_type = 'udhar' THEN t.amount ELSE 0 END), 0) -
                COALESCE(SUM(CASE WHEN t.tx_type = 'jama' THEN t.amount ELSE 0 END), 0) AS balance,
                COUNT(t.id) AS tx_count,
                MAX(t.created_at) AS last_tx_at
            FROM customers c
            LEFT JOIN transactions t ON c.id = t.customer_id
            GROUP BY c.id, c.name, c.phone
            ORDER BY balance DESC, c.name ASC
            """
        ).fetchall()
        return [dict(r) for r in rows]


def list_recent_transactions(limit: int = 30) -> list[dict[str, Any]]:
    """Return most recent transactions."""
    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT id, customer_id, customer_name, tx_type, amount, items, raw_transcript, source, created_at
            FROM transactions
            ORDER BY id DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()
        return [dict(r) for r in rows]


def get_dashboard_summary() -> dict[str, Any]:
    """Return aggregate ledger metrics for the main screen."""
    with get_connection() as conn:
        row = conn.execute(
            """
            SELECT
                COALESCE(SUM(CASE WHEN tx_type = 'udhar' THEN amount ELSE 0 END), 0) AS total_udhar,
                COALESCE(SUM(CASE WHEN tx_type = 'jama' THEN amount ELSE 0 END), 0) AS total_jama,
                COALESCE(SUM(CASE WHEN tx_type IN ('cash_sale', 'upi_sale') THEN amount ELSE 0 END), 0) AS total_sales,
                COALESCE(SUM(CASE WHEN tx_type = 'upi_sale' THEN amount ELSE 0 END), 0) AS upi_sales,
                COALESCE(SUM(CASE WHEN tx_type = 'cash_sale' THEN amount ELSE 0 END), 0) AS cash_sales,
                COUNT(*) AS tx_count
            FROM transactions
            """
        ).fetchone()
        data = dict(row)
        data["outstanding_udhar"] = max(0.0, float(data["total_udhar"]) - float(data["total_jama"]))
        return data


def delete_transaction(tx_id: int) -> bool:
    """Delete a transaction by id (for quick undo)."""
    with get_connection() as conn:
        cur = conn.execute("DELETE FROM transactions WHERE id = ?", (tx_id,))
        return cur.rowcount > 0
