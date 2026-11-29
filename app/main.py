"""FastAPI application entry point for BharatVoice Ledger."""

from __future__ import annotations

import math
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Query, status
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, field_validator

from app import db
from app.parser import INTENT_BALANCE_QUERY, parse_transcript

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"


@asynccontextmanager
async def lifespan(_app: FastAPI):
    db.init_db()
    yield


app = FastAPI(
    title="BharatVoice Ledger",
    description="Voice-first digital khata for small Indian kirana shopkeepers.",
    version="2.0.0",
    lifespan=lifespan,
)

app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


class ParseRequest(BaseModel):
    transcript: str = Field(..., min_length=1, max_length=500)


class TransactionCreateRequest(BaseModel):
    customer_name: str = Field(..., min_length=2, max_length=80)
    transaction_type: Literal["credit", "payment"]
    amount: float
    description: str = Field(default="", max_length=300)
    request_id: str = Field(..., min_length=4, max_length=128)

    @field_validator("customer_name")
    @classmethod
    def validate_customer_name(cls, value: str) -> str:
        cleaned = " ".join(value.strip().split())
        if len(cleaned) < 2:
            raise ValueError("Customer name must be at least 2 characters.")
        return cleaned

    @field_validator("amount")
    @classmethod
    def validate_amount(cls, value: float) -> float:
        if not math.isfinite(value) or value <= 0:
            raise ValueError("Amount must be a positive number.")
        if value > 10_000_000:
            raise ValueError("Amount exceeds maximum supported limit (₹1,00,00,000).")
        return round(float(value), 2)

    @field_validator("request_id")
    @classmethod
    def validate_request_id(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 4:
            raise ValueError("request_id must be at least 4 characters.")
        return cleaned


@app.get("/health")
def health_check() -> dict[str, str]:
    """Return service health status."""
    return {"status": "ok", "app": "BharatVoice Ledger"}


@app.get("/", include_in_schema=False)
def home() -> FileResponse:
    """Serve the BharatVoice Ledger web application."""
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/api/summary")
def api_summary() -> dict[str, object]:
    """Return aggregate ledger totals from SQLite."""
    return db.get_summary()


@app.get("/api/customers")
def api_customers(search: str = Query(default="", max_length=80)) -> dict[str, object]:
    """Return customers with calculated balances and optional name search."""
    return {"customers": db.list_customers(search=search)}


@app.get("/api/customers/lookup")
def api_customer_lookup(name: str = Query(..., min_length=1, max_length=80)) -> dict[str, object]:
    """Read-only balance lookup by customer name. Never creates a customer."""
    customer = db.find_customer_by_name(name)
    if not customer:
        return {
            "found": False,
            "customer_name": " ".join(name.strip().split()),
            "customer": None,
            "message": f"No ledger record found for {name.strip()}.",
        }
    return {
        "found": True,
        "customer_name": customer["name"],
        "customer": customer,
        "message": f"{customer['name']} owes ₹{customer['balance']:.2f}.",
    }


@app.get("/api/customers/{customer_id}/ledger")
def api_customer_ledger(customer_id: int) -> dict[str, object]:
    """Return a customer's balance summary and full transaction history."""
    ledger = db.get_customer_ledger(customer_id)
    if not ledger:
        raise HTTPException(status_code=404, detail="Customer not found.")
    return ledger


@app.get("/api/transactions")
def api_transactions(
    limit: int = Query(default=50, ge=1, le=200),
    transaction_type: str = Query(default=""),
    search: str = Query(default="", max_length=80),
) -> dict[str, object]:
    """Return saved transactions with optional type and search filters."""
    if transaction_type and transaction_type not in {"credit", "payment"}:
        raise HTTPException(status_code=422, detail="transaction_type must be 'credit' or 'payment'.")
    return {
        "transactions": db.list_transactions(
            limit=limit,
            transaction_type=transaction_type,
            search=search,
        )
    }


@app.post("/api/parse")
def api_parse(payload: ParseRequest) -> dict[str, object]:
    """Classify voice intent and parse fields deterministically without writing to SQLite."""
    known_customers = db.list_customer_names()
    parsed = parse_transcript(payload.transcript, known_customers=known_customers)
    if parsed["intent"] == INTENT_BALANCE_QUERY and parsed["customer_name"]:
        parsed["balance_result"] = db.find_customer_by_name(parsed["customer_name"])
    return parsed


@app.post("/api/transactions", status_code=status.HTTP_201_CREATED)
def api_create_transaction(payload: TransactionCreateRequest) -> dict[str, object]:
    """Save a user-confirmed transaction to SQLite with idempotency protection."""
    try:
        result = db.record_transaction(
            customer_name=payload.customer_name,
            transaction_type=payload.transaction_type,
            amount=payload.amount,
            description=payload.description,
            request_id=payload.request_id,
        )
    except db.DuplicateRequestError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Duplicate submission blocked: this transaction was already saved.",
        ) from exc

    return {
        **result,
        "summary": db.get_summary(),
    }
