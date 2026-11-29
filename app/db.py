"""SQLite persistence layer for BharatVoice Ledger."""

from __future__ import annotations

import os
import sqlite3
import unicodedata
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

DEFAULT_DB_PATH = Path(__file__).resolve().parent.parent / "data" / "ledger.db"


def get_db_path() -> Path:
    """Return the configured SQLite database file path."""
    raw = os.getenv("DATABASE_PATH", "").strip()
    return Path(raw) if raw else DEFAULT_DB_PATH


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def get_connection(db_path: Path | None = None) -> sqlite3.Connection:
    """Open a SQLite connection with foreign keys enabled and row dict access."""
    target = db_path or get_db_path()
    target.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(target, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def init_db(db_path: Path | None = None) -> None:
    """Create persistent customers and transactions tables if they do not exist."""
    with get_connection(db_path) as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS customers (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                name_normalized TEXT NOT NULL UNIQUE,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS transactions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                customer_id INTEGER NOT NULL REFERENCES customers(id) ON DELETE RESTRICT,
                transaction_type TEXT NOT NULL CHECK(transaction_type IN ('credit', 'payment')),
                amount REAL NOT NULL CHECK(amount > 0),
                description TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL,
                request_id TEXT NOT NULL UNIQUE
            );

            CREATE INDEX IF NOT EXISTS idx_transactions_customer_id
                ON transactions(customer_id);
            CREATE INDEX IF NOT EXISTS idx_transactions_created_at
                ON transactions(created_at DESC, id DESC);
            """
        )


def normalize_customer_name(name: str) -> str:
    """Normalize customer name with Unicode NFC for case-insensitive lookup."""
    nfc = unicodedata.normalize("NFC", name)
    return " ".join(nfc.strip().split()).lower()


def _format_customer_row(row: sqlite3.Row) -> dict[str, Any]:
    total_credit = round(float(row["total_credit"] or 0.0), 2)
    total_payments = round(float(row["total_payments"] or 0.0), 2)
    balance = round(total_credit - total_payments, 2)
    return {
        "id": row["id"],
        "name": row["name"],
        "created_at": row["created_at"],
        "total_credit": total_credit,
        "total_payments": total_payments,
        "balance": balance,
        "transaction_count": int(row["transaction_count"] or 0),
        "last_transaction_at": row["last_transaction_at"] if "last_transaction_at" in row.keys() else None,
    }


def get_summary(db_path: Path | None = None) -> dict[str, Any]:
    """Return aggregate ledger totals derived from saved SQLite records."""
    with get_connection(db_path) as conn:
        row = conn.execute(
            """
            SELECT
                COALESCE(SUM(CASE WHEN transaction_type = 'credit' THEN amount ELSE 0 END), 0) AS total_credit,
                COALESCE(SUM(CASE WHEN transaction_type = 'payment' THEN amount ELSE 0 END), 0) AS total_payments,
                COUNT(*) AS transaction_count
            FROM transactions
            """
        ).fetchone()
        cust_row = conn.execute("SELECT COUNT(*) AS customer_count FROM customers").fetchone()

    total_credit = round(float(row["total_credit"] or 0.0), 2)
    total_payments = round(float(row["total_payments"] or 0.0), 2)
    return {
        "total_outstanding": round(total_credit - total_payments, 2),
        "total_credit": total_credit,
        "total_payments": total_payments,
        "customer_count": int(cust_row["customer_count"] or 0),
        "transaction_count": int(row["transaction_count"] or 0),
    }


def list_customer_names(db_path: Path | None = None) -> list[str]:
    """Return all saved customer display names for read-only transcript matching."""
    with get_connection(db_path) as conn:
        rows = conn.execute("SELECT name FROM customers ORDER BY LENGTH(name) DESC, id ASC").fetchall()
    return [str(row["name"]) for row in rows]


def list_customers(search: str = "", db_path: Path | None = None) -> list[dict[str, Any]]:
    """List customers with calculated balances and last transaction timestamps."""
    query = """
        SELECT
            c.id,
            c.name,
            c.created_at,
            COALESCE(SUM(CASE WHEN t.transaction_type = 'credit' THEN t.amount ELSE 0 END), 0) AS total_credit,
            COALESCE(SUM(CASE WHEN t.transaction_type = 'payment' THEN t.amount ELSE 0 END), 0) AS total_payments,
            COUNT(t.id) AS transaction_count,
            MAX(t.created_at) AS last_transaction_at
        FROM customers c
        LEFT JOIN transactions t ON t.customer_id = c.id
    """
    params: list[Any] = []
    clean_search = normalize_customer_name(search)
    if clean_search:
        query += " WHERE c.name_normalized LIKE ?"
        params.append(f"%{clean_search}%")

    query += """
        GROUP BY c.id, c.name, c.created_at
        ORDER BY (total_credit - total_payments) DESC, c.name ASC
    """
    with get_connection(db_path) as conn:
        rows = conn.execute(query, params).fetchall()
    return [_format_customer_row(row) for row in rows]


def find_customer_by_name(
    name: str, recent_limit: int = 5, db_path: Path | None = None
) -> dict[str, Any] | None:
    """Read-only lookup of a customer by normalized name, including recent transactions."""
    normalized = normalize_customer_name(name)
    if not normalized:
        return None
    with get_connection(db_path) as conn:
        row = conn.execute(
            """
            SELECT
                c.id,
                c.name,
                c.created_at,
                COALESCE(SUM(CASE WHEN t.transaction_type = 'credit' THEN t.amount ELSE 0 END), 0) AS total_credit,
                COALESCE(SUM(CASE WHEN t.transaction_type = 'payment' THEN t.amount ELSE 0 END), 0) AS total_payments,
                COUNT(t.id) AS transaction_count,
                MAX(t.created_at) AS last_transaction_at
            FROM customers c
            LEFT JOIN transactions t ON t.customer_id = c.id
            WHERE c.name_normalized = ?
            GROUP BY c.id, c.name, c.created_at
            """,
            (normalized,),
        ).fetchone()
        if not row:
            return None

        recent_rows = conn.execute(
            """
            SELECT id, customer_id, transaction_type, amount, description, created_at, request_id
            FROM transactions
            WHERE customer_id = ?
            ORDER BY id DESC
            LIMIT ?
            """,
            (row["id"], recent_limit),
        ).fetchall()

    customer = _format_customer_row(row)
    customer["recent_transactions"] = [dict(tx) for tx in recent_rows]
    return customer


def get_customer_ledger(customer_id: int, db_path: Path | None = None) -> dict[str, Any] | None:
    """Return a customer's summary and full transaction history."""
    with get_connection(db_path) as conn:
        cust_row = conn.execute(
            """
            SELECT
                c.id,
                c.name,
                c.created_at,
                COALESCE(SUM(CASE WHEN t.transaction_type = 'credit' THEN t.amount ELSE 0 END), 0) AS total_credit,
                COALESCE(SUM(CASE WHEN t.transaction_type = 'payment' THEN t.amount ELSE 0 END), 0) AS total_payments,
                COUNT(t.id) AS transaction_count,
                MAX(t.created_at) AS last_transaction_at
            FROM customers c
            LEFT JOIN transactions t ON t.customer_id = c.id
            WHERE c.id = ?
            GROUP BY c.id, c.name, c.created_at
            """,
            (customer_id,),
        ).fetchone()
        if not cust_row:
            return None

        tx_rows = conn.execute(
            """
            SELECT id, customer_id, transaction_type, amount, description, created_at, request_id
            FROM transactions
            WHERE customer_id = ?
            ORDER BY id DESC
            """,
            (customer_id,),
        ).fetchall()

    return {
        "customer": _format_customer_row(cust_row),
        "transactions": [dict(row) for row in tx_rows],
    }


def list_transactions(
    limit: int = 50,
    transaction_type: str = "",
    search: str = "",
    db_path: Path | None = None,
) -> list[dict[str, Any]]:
    """Return saved transactions with optional type and customer/note search filters."""
    safe_limit = max(1, min(limit, 200))
    clauses: list[str] = []
    params: list[Any] = []

    if transaction_type in {"credit", "payment"}:
        clauses.append("t.transaction_type = ?")
        params.append(transaction_type)

    clean_search = normalize_customer_name(search)
    if clean_search:
        clauses.append("(c.name_normalized LIKE ? OR LOWER(t.description) LIKE ?)")
        like = f"%{clean_search}%"
        params.extend([like, like])

    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    sql = f"""
        SELECT
            t.id,
            t.customer_id,
            c.name AS customer_name,
            t.transaction_type,
            t.amount,
            t.description,
            t.created_at,
            t.request_id
        FROM transactions t
        JOIN customers c ON c.id = t.customer_id
        {where_sql}
        ORDER BY t.id DESC
        LIMIT ?
    """
    params.append(safe_limit)

    with get_connection(db_path) as conn:
        rows = conn.execute(sql, params).fetchall()
    return [dict(row) for row in rows]


def list_recent_transactions(limit: int = 20, db_path: Path | None = None) -> list[dict[str, Any]]:
    """Backward-compatible helper for recent transactions."""
    return list_transactions(limit=limit, db_path=db_path)


class DuplicateRequestError(Exception):
    """Raised when a transaction with the same request_id was already recorded."""


def record_transaction(
    customer_name: str,
    transaction_type: str,
    amount: float,
    description: str,
    request_id: str,
    db_path: Path | None = None,
) -> dict[str, Any]:
    """Atomically persist a confirmed transaction and return updated customer balance."""
    clean_name = " ".join(unicodedata.normalize("NFC", customer_name).strip().split())
    normalized = clean_name.lower()
    now = _utc_now()
    rounded_amount = round(float(amount), 2)

    conn = get_connection(db_path)
    try:
        conn.execute("BEGIN IMMEDIATE;")

        existing_req = conn.execute(
            "SELECT id FROM transactions WHERE request_id = ?",
            (request_id,),
        ).fetchone()
        if existing_req:
            conn.rollback()
            raise DuplicateRequestError("Duplicate transaction request_id.")

        cust_row = conn.execute(
            "SELECT id, name FROM customers WHERE name_normalized = ?",
            (normalized,),
        ).fetchone()
        if cust_row:
            customer_id = int(cust_row["id"])
            stored_name = str(cust_row["name"])
        else:
            cursor = conn.execute(
                "INSERT INTO customers (name, name_normalized, created_at) VALUES (?, ?, ?)",
                (clean_name, normalized, now),
            )
            customer_id = int(cursor.lastrowid)
            stored_name = clean_name

        try:
            tx_cursor = conn.execute(
                """
                INSERT INTO transactions (
                    customer_id, transaction_type, amount, description, created_at, request_id
                ) VALUES (?, ?, ?, ?, ?, ?)
                """,
                (customer_id, transaction_type, rounded_amount, description.strip(), now, request_id),
            )
        except sqlite3.IntegrityError as exc:
            conn.rollback()
            raise DuplicateRequestError("Duplicate transaction request_id.") from exc

        tx_id = int(tx_cursor.lastrowid)
        conn.commit()

        bal_row = conn.execute(
            """
            SELECT
                c.id,
                c.name,
                c.created_at,
                COALESCE(SUM(CASE WHEN t.transaction_type = 'credit' THEN t.amount ELSE 0 END), 0) AS total_credit,
                COALESCE(SUM(CASE WHEN t.transaction_type = 'payment' THEN t.amount ELSE 0 END), 0) AS total_payments,
                COUNT(t.id) AS transaction_count,
                MAX(t.created_at) AS last_transaction_at
            FROM customers c
            LEFT JOIN transactions t ON t.customer_id = c.id
            WHERE c.id = ?
            GROUP BY c.id, c.name, c.created_at
            """,
            (customer_id,),
        ).fetchone()
    except Exception:
        if conn.in_transaction:
            conn.rollback()
        raise
    finally:
        conn.close()

    customer_summary = _format_customer_row(bal_row)
    return {
        "transaction": {
            "id": tx_id,
            "customer_id": customer_id,
            "customer_name": stored_name,
            "transaction_type": transaction_type,
            "amount": rounded_amount,
            "description": description.strip(),
            "created_at": now,
            "request_id": request_id,
        },
        "customer": customer_summary,
    }
