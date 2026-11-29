"""Regression tests for intent classification, multilingual parsing, SQLite ledger, and API routes."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app import db
from app.main import app


@pytest.fixture()
def ledger_client(tmp_path, monkeypatch):
    """Provide a TestClient backed by an isolated temporary SQLite database."""
    test_db = tmp_path / "test_ledger.db"
    monkeypatch.setenv("DATABASE_PATH", str(test_db))
    db.init_db(test_db)
    with TestClient(app) as client:
        yield client, test_db


@pytest.mark.parametrize(
    ("transcript", "expected_intent", "expected_customer", "expected_amount", "expected_type"),
    [
        # Required ADD_CREDIT cases
        ("Ramesh account lo 500 add cheyyi.", "ADD_CREDIT", "Ramesh", 500, "credit"),
        ("Suresh 500 baaki ga raayi.", "ADD_CREDIT", "Suresh", 500, "credit"),
        ("Ramesh ki 500 rupees udhaar add cheyyi.", "ADD_CREDIT", "Ramesh", 500, "credit"),
        ("రమేష్ అకౌంట్లో ₹500 యాడ్ చేయు.", "ADD_CREDIT", "రమేష్", 500, "credit"),
        ("రమేష్కు ₹500 బాకీగా రాయండి.", "ADD_CREDIT", "రమేష్", 500, "credit"),
        ("రమేష్కు 500 రూపాయలు అప్పు రాయండి.", "ADD_CREDIT", "రమేష్", 500, "credit"),
        ("రమేష్ ఖాతాలో 500 రూపాయలు జమ చేయి.", "ADD_CREDIT", "రమేష్", 500, "credit"),
        ("Add ₹500 credit for Ramesh.", "ADD_CREDIT", "Ramesh", 500, "credit"),
        ("Ramesh owes me 500 rupees.", "ADD_CREDIT", "Ramesh", 500, "credit"),
        ("Add ₹500 to Ramesh's credit account.", "ADD_CREDIT", "Ramesh", 500, "credit"),
        # Required RECORD_PAYMENT cases
        ("Ramesh 200 chellinchadu.", "RECORD_PAYMENT", "Ramesh", 200, "payment"),
        ("Ramesh paid 200 rupees.", "RECORD_PAYMENT", "Ramesh", 200, "payment"),
        ("Ramesh 200 rupees payment chesadu.", "RECORD_PAYMENT", "Ramesh", 200, "payment"),
        ("Ramesh gave 200 rupees payment.", "RECORD_PAYMENT", "Ramesh", 200, "payment"),
        ("రమేష్ ₹200 చెల్లించాడు.", "RECORD_PAYMENT", "రమేష్", 200, "payment"),
        ("రమేష్ 200 రూపాయలు ఇచ్చాడు.", "RECORD_PAYMENT", "రమేష్", 200, "payment"),
        ("రమేష్ అకౌంట్లో 200 రూపాయల పేమెంట్ నమోదు చేయి.", "RECORD_PAYMENT", "రమేష్", 200, "payment"),
        ("రమేష్ 200 కట్టాడు.", "RECORD_PAYMENT", "రమేష్", 200, "payment"),
        ("Record a payment of ₹200 from Ramesh.", "RECORD_PAYMENT", "Ramesh", 200, "payment"),
        ("Ramesh gave me ₹200.", "RECORD_PAYMENT", "Ramesh", 200, "payment"),
    ],
)
def test_parse_credit_and_payment_intents(
    ledger_client,
    transcript: str,
    expected_intent: str,
    expected_customer: str,
    expected_amount: float,
    expected_type: str,
) -> None:
    client, _ = ledger_client
    response = client.post("/api/parse", json={"transcript": transcript})
    assert response.status_code == 200
    data = response.json()
    assert data["intent"] == expected_intent
    assert data["customer_name"] == expected_customer
    assert data["amount"] == expected_amount
    assert data["transaction_type"] == expected_type
    assert data["confidence"] == "high"
    assert data["needs_clarification"] is False


@pytest.mark.parametrize(
    ("transcript", "expected_customer"),
    [
        # Telugu
        ("రమేష్ ఎంత బాకీ ఉన్నాడు?", "రమేష్"),
        ("రమేష్ ఖాతాలో ఎంత బాకీ ఉంది?", "రమేష్"),
        ("రమేష్ ఎంత అప్పు ఉన్నాడు?", "రమేష్"),
        ("రమేష్ బ్యాలెన్స్ ఎంత?", "రమేష్"),
        ("రమేష్ ఇంకా ఎంత ఇవ్వాలి?", "రమేష్"),
        # Roman Telugu
        ("Ramesh entha baki unnadu?", "Ramesh"),
        ("Ramesh account lo entha undi?", "Ramesh"),
        ("Ramesh ki inka entha ivvali?", "Ramesh"),
        ("Ramesh balance entha?", "Ramesh"),
        # English
        ("How much does Ramesh owe?", "Ramesh"),
        ("How much does Ramesh owe me?", "Ramesh"),
        ("What is Ramesh's outstanding balance?", "Ramesh"),
        ("Check Ramesh's balance.", "Ramesh"),
        ("Show Ramesh's khata.", "Ramesh"),
    ],
)
def test_parse_balance_query_intents(ledger_client, transcript: str, expected_customer: str) -> None:
    client, _ = ledger_client
    response = client.post("/api/parse", json={"transcript": transcript})
    assert response.status_code == 200
    data = response.json()
    assert data["intent"] == "BALANCE_QUERY"
    assert data["customer_name"] == expected_customer
    assert data["amount"] is None
    assert data["transaction_type"] is None
    assert data["needs_clarification"] is False
    assert data["balance_result"] is None

    # Balance queries must never create customers or transactions
    summary = client.get("/api/summary").json()
    assert summary["customer_count"] == 0
    assert summary["transaction_count"] == 0


@pytest.mark.parametrize(
    "transcript",
    [
        "Ramesh account lo 500.",
        "Add money.",
        "500 rupees.",
        "Ramesh credit 500 payment",
        "Ramesh account lo 100 or 200 rupees credit add cheyyi",
        "₹500 add cheyyi.",
    ],
)
def test_parse_unknown_or_ambiguous_never_defaults_to_credit_without_clarification(
    ledger_client, transcript: str
) -> None:
    client, _ = ledger_client
    response = client.post("/api/parse", json={"transcript": transcript})
    assert response.status_code == 200
    data = response.json()
    assert data["intent"] == "UNKNOWN_OR_AMBIGUOUS"
    assert data["needs_clarification"] is True


def test_missing_customer_balance_query_returns_truthful_not_found(ledger_client) -> None:
    client, _ = ledger_client
    parse_res = client.post("/api/parse", json={"transcript": "How much does Ramesh owe?"})
    assert parse_res.status_code == 200
    assert parse_res.json()["balance_result"] is None

    lookup_res = client.get("/api/customers/lookup", params={"name": "Ramesh"})
    assert lookup_res.status_code == 200
    lookup_data = lookup_res.json()
    assert lookup_data["found"] is False
    assert lookup_data["customer"] is None

    # Confirm no customer was created
    assert client.get("/api/summary").json()["customer_count"] == 0


def test_full_ledger_flow_balances_idempotency_and_views(ledger_client) -> None:
    client, test_db = ledger_client

    # 1. Confirm a credit transaction
    credit_res = client.post(
        "/api/transactions",
        json={
            "customer_name": "Ramesh",
            "transaction_type": "credit",
            "amount": 500,
            "description": "Ramesh account lo 500 add cheyyi.",
            "request_id": "req-credit-1",
        },
    )
    assert credit_res.status_code == 201
    assert credit_res.json()["customer"]["balance"] == 500.0
    customer_id = credit_res.json()["customer"]["id"]

    # 2. Duplicate request_id must be rejected
    dup_res = client.post(
        "/api/transactions",
        json={
            "customer_name": "Ramesh",
            "transaction_type": "credit",
            "amount": 500,
            "description": "Duplicate",
            "request_id": "req-credit-1",
        },
    )
    assert dup_res.status_code == 409

    # 3. Confirm a payment transaction
    pay_res = client.post(
        "/api/transactions",
        json={
            "customer_name": "ramesh",
            "transaction_type": "payment",
            "amount": 200,
            "description": "Ramesh 200 chellinchadu.",
            "request_id": "req-pay-1",
        },
    )
    assert pay_res.status_code == 201
    assert pay_res.json()["customer"]["balance"] == 300.0

    # 4. Balance query returns existing balance and leaves counts/balances unchanged
    before_summary = client.get("/api/summary").json()
    bal_res = client.post("/api/parse", json={"transcript": "Ramesh account lo entha undi?"})
    assert bal_res.status_code == 200
    bal_data = bal_res.json()
    assert bal_data["intent"] == "BALANCE_QUERY"
    assert bal_data["balance_result"]["balance"] == 300.0
    assert bal_data["balance_result"]["total_credit"] == 500.0
    assert bal_data["balance_result"]["total_payments"] == 200.0
    assert bal_data["balance_result"]["transaction_count"] == 2
    assert len(bal_data["balance_result"]["recent_transactions"]) == 2
    after_summary = client.get("/api/summary").json()
    assert after_summary == before_summary

    # 5. Customers and Transactions endpoints retrieve real DB info & filters
    cust_list = client.get("/api/customers", params={"search": "ram"}).json()["customers"]
    assert len(cust_list) == 1
    assert cust_list[0]["balance"] == 300.0
    assert cust_list[0]["last_transaction_at"] is not None

    ledger = client.get(f"/api/customers/{customer_id}/ledger").json()
    assert len(ledger["transactions"]) == 2

    only_payments = client.get("/api/transactions", params={"transaction_type": "payment"}).json()["transactions"]
    assert len(only_payments) == 1
    assert only_payments[0]["amount"] == 200.0

    # 6. Telugu customer persisted and matched from SQLite
    tel_res = client.post(
        "/api/transactions",
        json={
            "customer_name": "రమేష్",
            "transaction_type": "credit",
            "amount": 500,
            "description": "రమేష్ అకౌంట్లో ₹500 యాడ్ చేయు.",
            "request_id": "req-tel-1",
        },
    )
    assert tel_res.status_code == 201
    tel_bal = client.post("/api/parse", json={"transcript": "రమేష్ ఎంత బాకీ ఉన్నాడు?"}).json()
    assert tel_bal["intent"] == "BALANCE_QUERY"
    assert tel_bal["customer_name"] == "రమేష్"
    assert tel_bal["customer_exists"] is True
    assert tel_bal["balance_result"]["balance"] == 500.0

    # 7. Persistence across fresh DB connection
    db.init_db(test_db)
    persisted = db.get_summary(test_db)
    assert persisted["customer_count"] == 2
    assert persisted["transaction_count"] == 3
    assert persisted["total_outstanding"] == 800.0


def test_create_transaction_rejects_invalid_amount(ledger_client) -> None:
    client, _ = ledger_client
    response = client.post(
        "/api/transactions",
        json={
            "customer_name": "Ramesh",
            "transaction_type": "credit",
            "amount": 0,
            "description": "Zero amount",
            "request_id": "req-zero-1",
        },
    )
    assert response.status_code == 422
