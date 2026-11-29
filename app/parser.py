"""Deterministic intent classifier and multilingual ledger parser."""

from __future__ import annotations

import re
import unicodedata
from typing import Any

INTENT_ADD_CREDIT = "ADD_CREDIT"
INTENT_RECORD_PAYMENT = "RECORD_PAYMENT"
INTENT_BALANCE_QUERY = "BALANCE_QUERY"
INTENT_UNKNOWN = "UNKNOWN_OR_AMBIGUOUS"

WORD_TOKEN_RE = re.compile(r"[\u0C00-\u0C7Fa-zA-Z]+")
TELUGU_DIGITS = str.maketrans("౦౧౨౩౪౫౬౭౮౯", "0123456789")

EXPLICIT_CREDIT_WORDS = {
    # English / Roman Telugu
    "credit",
    "udhaar",
    "udhar",
    "baaki",
    "baki",
    "appu",
    "owes",
    "owe",
    "owed",
    "due",
    # Telugu script
    "బాకీ",
    "బాకీగా",
    "అప్పు",
    "అప్పుగా",
    "క్రెడిట్",
    "జమ",
}

GENERIC_ADD_WORDS = {
    "add",
    "యాడ్",
    "చేర్చు",
    "వేయి",
    "వేయండి",
}

EXPLICIT_PAYMENT_WORDS = {
    # English / Roman Telugu
    "payment",
    "paid",
    "pay",
    "gave",
    "given",
    "received",
    "return",
    "returned",
    "ichadu",
    "ichindi",
    "icharu",
    "kattadu",
    "kattindi",
    "kattaru",
    "chellinchadu",
    "chellinchindi",
    "chellincharu",
    "settled",
    "clear",
    # Telugu script
    "పేమెంట్",
    "చెల్లించాడు",
    "చెల్లించింది",
    "చెల్లించారు",
    "ఇచ్చాడు",
    "ఇచ్చింది",
    "ఇచ్చారు",
    "కట్టాడు",
    "కట్టింది",
    "కట్టారు",
    "తీర్చాడు",
    "తీర్చింది",
}

BALANCE_INTERROGATIVE_WORDS = {
    "entha",
    "unnadu",
    "undi",
    "ivvali",
    "balance",
    "ఎంత",
    "ఉన్నాడు",
    "ఉంది",
    "ఇవ్వాలి",
    "బ్యాలెన్స్",
}

BALANCE_QUERY_PATTERNS = [
    # English
    re.compile(
        r"\bhow\s+much\s+does\s+(?P<name>[\u0C00-\u0C7Fa-zA-Z][\u0C00-\u0C7Fa-zA-Z\s'.-]{0,50}?)\s+owe(?:\s+me)?\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(?:what\s+is|check|tell\s+me|show)\s+(?P<name>[\u0C00-\u0C7Fa-zA-Z][\u0C00-\u0C7Fa-zA-Z\s'.-]{0,50}?)(?:'s|’s|s)?\s+(?:outstanding\s+)?(?:balance|dues|baaki|udhaar|khata)\b",
        re.IGNORECASE,
    ),
    # Roman Telugu
    re.compile(
        r"^\s*(?P<name>[\u0C00-\u0C7Fa-zA-Z][\u0C00-\u0C7Fa-zA-Z\s'.-]{0,50}?)\s+(?:account\s+lo|ki|ku)?\s*(?:inka\s+)?entha\s+(?:baki|baaki|udhaar|undi|unnadu|ivvali|balance)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"^\s*(?P<name>[\u0C00-\u0C7Fa-zA-Z][\u0C00-\u0C7Fa-zA-Z\s'.-]{0,50}?)\s+(?:balance|baki|baaki)\s+entha\b",
        re.IGNORECASE,
    ),
    # Telugu script
    re.compile(
        r"^\s*(?P<name>[\u0C00-\u0C7Fa-zA-Z][\u0C00-\u0C7Fa-zA-Z\s'.-]{0,50}?)\s+(?:ఖాతాలో|అకౌంట్లో|కి|కు)?\s*(?:ఇంకా\s+)?ఎంత\s+(?:బాకీ|అప్పు|ఉంది|ఉన్నాడు|ఇవ్వాలి|బ్యాలెన్స్)\b"
    ),
    re.compile(
        r"^\s*(?P<name>[\u0C00-\u0C7Fa-zA-Z][\u0C00-\u0C7Fa-zA-Z\s'.-]{0,50}?)\s+(?:బ్యాలెన్స్|బాకీ|అప్పు)\s+ఎంత\b"
    ),
]

STOPWORDS = {
    # English / Roman Telugu
    "a", "an", "the", "and", "or", "record", "entry", "chesadu", "chesindi", "chesaru",
    "cheyyi", "cheyi", "chey", "cheyandi", "rayi", "raayi", "rayandi", "ga", "please", "pls",
    "account", "acc", "khata", "khatabook", "lo", "mein", "me", "ki", "ku", "ko", "ka", "ke",
    "to", "for", "from", "in", "on", "of", "rs", "inr", "rupee", "rupees", "rupaayalu", "rupayalu",
    "amount", "money", "balance", "outstanding", "how", "much", "does", "is", "what", "check", "show",
    "tell", "entha", "unnadu", "undi", "inka", "ivvali", "garu", "bhai", "ji",
    # Telugu script
    "అకౌంట్లో", "అకౌంట్", "ఖాతాలో", "ఖాతా", "లో", "కు", "కి", "నుండి", "దగ్గర",
    "రూపాయలు", "రూపాయల", "రూపాయి", "చేయు", "చేయి", "చేయండి", "రాయండి", "రాయి",
    "నమోదు", "నాకు", "ఎంత", "ఇంకా", "ఇవ్వాలి", "ఉన్నాడు", "ఉంది", "ఉన్నారు",
    "బ్యాలెన్స్", "చూపించు", "గారు",
} | EXPLICIT_CREDIT_WORDS | GENERIC_ADD_WORDS | EXPLICIT_PAYMENT_WORDS

AMOUNT_PATTERN = re.compile(
    r"(?:₹\s*|rs\.?\s*|inr\s*)?(?P<num>-?(?:\d{1,3}(?:,\d{2,3})+|\d+)(?:\.\d{1,2})?)\s*(?:/-|rupees?|rs\.?|inr|rupaayalu|rupayalu|రూపాయలు|రూపాయల)?",
    re.IGNORECASE,
)

CUSTOMER_PATTERNS = [
    # Telugu: "రమేష్ అకౌంట్లో ...", "రమేష్ ఖాతాలో ..."
    re.compile(r"^\s*(?P<name>[\u0C00-\u0C7Fa-zA-Z][\u0C00-\u0C7Fa-zA-Z\s'.-]{0,50}?)\s+(?:అకౌంట్లో|అకౌంట్\s+లో|ఖాతాలో|ఖాతా\s+లో)\b"),
    # Telugu attached suffix: "రమేష్కు ...", "రమేష్కి ..." or spaced "రమేష్ కు ..."
    re.compile(r"^\s*(?P<name>[\u0C00-\u0C7F]{2,40}?)(?:కు|కి)(?=\s|$)"),
    re.compile(r"^\s*(?P<name>[\u0C00-\u0C7Fa-zA-Z][\u0C00-\u0C7Fa-zA-Z\s'.-]{0,50}?)\s+(?:కు|కి)\b"),
    # Roman Telugu: "Ramesh account lo ...", "Ramesh ki ..."
    re.compile(r"^\s*(?P<name>[\u0C00-\u0C7Fa-zA-Z][\u0C00-\u0C7Fa-zA-Z\s'.-]{0,50}?)\s+(?:account\s+lo|account\s+mein|account\s+me|ki|ku|ko)\b", re.IGNORECASE),
    # Subject-first payment/credit/owe: "రమేష్ ₹200 చెల్లించాడు", "Suresh 500 baaki ga raayi", "Ramesh paid 200"
    re.compile(r"^\s*(?P<name>[\u0C00-\u0C7Fa-zA-Z][\u0C00-\u0C7Fa-zA-Z\s'.-]{0,50}?)\s+(?:₹|\d|paid|gave|owes|owe|returned|payment|chellinch|ichadu|ichindi|kattadu|చెల్లించ|ఇచ్చా|కట్టా)"),
    # English possessive credit account: "Add ₹500 to Ramesh's credit account"
    re.compile(r"\bto\s+(?P<name>[\u0C00-\u0C7Fa-zA-Z][\u0C00-\u0C7Fa-zA-Z\s'.-]{0,50}?)(?:'s|’s)\s+(?:credit\s+)?account\b", re.IGNORECASE),
    # English prepositional: "... for Ramesh", "... from Ramesh", "... to Ramesh"
    re.compile(r"\b(?:for|from|to)\s+(?P<name>[\u0C00-\u0C7Fa-zA-Z][\u0C00-\u0C7Fa-zA-Z\s'.-]{1,50}?)\s*$", re.IGNORECASE),
]


def _normalize_input(text: str) -> str:
    """Apply Unicode NFC normalization and collapse redundant whitespace."""
    normalized = unicodedata.normalize("NFC", text)
    return " ".join(normalized.strip().split())


def _is_ascii_word(word: str) -> bool:
    return all("a" <= ch.lower() <= "z" or ch in "'.-" for ch in word)


def _strip_attached_suffix(token: str) -> str:
    """Strip common attached Telugu/English possessive/dative suffixes from a name token."""
    cleaned = token.strip("'.-,।!?")
    if cleaned.lower().endswith("'s") or cleaned.lower().endswith("’s"):
        cleaned = cleaned[:-2]
    if len(cleaned) >= 4 and (cleaned.endswith("కు") or cleaned.endswith("కి")):
        cleaned = cleaned[:-2]
    return cleaned


def _clean_customer_candidate(raw: str) -> str | None:
    """Clean a candidate customer name while preserving its original script."""
    cleaned = re.sub(r"[^\u0C00-\u0C7Fa-zA-Z\s'.-]", " ", raw)
    tokens = [_strip_attached_suffix(tok) for tok in cleaned.split()]
    filtered = [tok for tok in tokens if tok and tok.lower() not in STOPWORDS]
    if not filtered:
        return None

    formatted_parts = [part.capitalize() if _is_ascii_word(part) else part for part in filtered]
    name = " ".join(formatted_parts)
    return name if len(name) >= 2 else None


def _match_known_customer(text: str, known_customers: list[str] | None) -> str | None:
    """Match an existing SQLite customer name in the transcript before generic extraction."""
    if not known_customers:
        return None

    text_nfc = unicodedata.normalize("NFC", text)
    text_lower = text_nfc.lower()
    # Longest names first to avoid partial match on multi-word names
    for stored_name in sorted(known_customers, key=len, reverse=True):
        candidate = unicodedata.normalize("NFC", stored_name).strip()
        if not candidate:
            continue
        escaped = re.escape(candidate.lower())
        # Allow start/space/punctuation before, and space/punctuation/possessive/Telugu suffix after
        pattern = re.compile(
            rf"(?:^|[\s,(]){escaped}(?:$|[\s.,!?'’)]|'s|’s|కు|కి)"
        )
        if pattern.search(text_lower):
            return stored_name
    return None


def _extract_amount(text: str) -> tuple[int | float | None, str | None]:
    normalized_digits = text.translate(TELUGU_DIGITS)
    matches: list[float] = []
    for match in AMOUNT_PATTERN.finditer(normalized_digits):
        raw_num = match.group("num").replace(",", "")
        try:
            value = float(raw_num)
        except ValueError:
            continue
        matches.append(value)

    if not matches:
        return None, "No numeric amount found. Please enter a positive amount in rupees."
    if len(set(matches)) > 1:
        return None, "Multiple amounts detected. Please confirm the exact amount."

    amount = round(matches[0], 2)
    if amount <= 0:
        return None, "Amount must be greater than zero."
    if amount > 10_000_000:
        return None, "Amount is unusually large. Please verify and enter manually."
    return (int(amount) if amount.is_integer() else amount), None


def _is_balance_query(text: str, tokens: set[str], has_numeric_amount: bool) -> bool:
    """Explicitly classify balance enquiries BEFORE transaction field extraction."""
    for pattern in BALANCE_QUERY_PATTERNS:
        if pattern.search(text):
            return True

    lower = text.lower()
    has_interrogative = bool(tokens & BALANCE_INTERROGATIVE_WORDS) or "how much" in lower
    has_khata_check = ("check" in tokens or "show" in tokens or "what" in tokens) and bool(
        tokens & {"balance", "khata", "khatabook", "dues", "baaki", "baki", "owe", "బ్యాలెన్స్", "ఖాతా"}
    )
    if not has_numeric_amount and (has_interrogative or has_khata_check):
        return True
    return False


def _extract_balance_customer(text: str, known_customers: list[str] | None) -> str | None:
    matched = _match_known_customer(text, known_customers)
    if matched:
        return matched
    for pattern in BALANCE_QUERY_PATTERNS:
        match = pattern.search(text)
        if match:
            candidate = _clean_customer_candidate(match.group("name"))
            if candidate:
                return candidate
    return _extract_transaction_customer(text, known_customers)


def _extract_transaction_type(text: str, tokens: set[str], has_numeric_amount: bool) -> tuple[str | None, str | None]:
    has_explicit_credit = bool(tokens & EXPLICIT_CREDIT_WORDS)
    has_generic_add = bool(tokens & GENERIC_ADD_WORDS)
    has_explicit_payment = bool(tokens & EXPLICIT_PAYMENT_WORDS)

    if has_explicit_credit and has_explicit_payment:
        return None, "Conflicting credit and payment keywords detected. Please select the transaction type."
    if has_explicit_payment:
        return "payment", None
    if has_explicit_credit:
        return "credit", None
    # Generic "add" only resolves to credit when there is an amount or account context
    if has_generic_add and (has_numeric_amount or bool(tokens & {"account", "khata", "అకౌంట్లో", "ఖాతాలో", "lo"})):
        return "credit", None
    return None, "Could not determine whether this is Credit or Payment. Please select one."


def _extract_transaction_customer(text: str, known_customers: list[str] | None) -> str | None:
    matched = _match_known_customer(text, known_customers)
    if matched:
        return matched

    for pattern in CUSTOMER_PATTERNS:
        match = pattern.search(text)
        if match:
            candidate = _clean_customer_candidate(match.group("name"))
            if candidate:
                return candidate

    without_numbers = re.sub(r"-?(?:\d{1,3}(?:,\d{2,3})+|\d+)(?:\.\d{1,2})?", " ", text)
    return _clean_customer_candidate(without_numbers)


def parse_transcript(transcript: str, known_customers: list[str] | None = None) -> dict[str, Any]:
    """Classify intent first, then extract fields deterministically without writing to SQLite."""
    text = _normalize_input(transcript)
    if not text:
        return {
            "intent": INTENT_UNKNOWN,
            "transcript": "",
            "customer_name": None,
            "customer_exists": False,
            "amount": None,
            "transaction_type": None,
            "description": "",
            "confidence": "low",
            "needs_clarification": True,
            "needs_review": True,
            "clarification": "Transcript is empty. Speak or type a transaction.",
            "warnings": ["Transcript is empty."],
        }

    tokens = {tok.lower() for tok in WORD_TOKEN_RE.findall(text)}
    has_numeric_amount = bool(AMOUNT_PATTERN.search(text.translate(TELUGU_DIGITS)))

    # Stage 1: Explicit BALANCE_QUERY classification before transaction extraction
    if _is_balance_query(text, tokens, has_numeric_amount):
        customer_name = _extract_balance_customer(text, known_customers)
        known_set = {normalize_name for normalize_name in (c.lower() for c in (known_customers or []))}
        customer_exists = bool(customer_name and customer_name.lower() in known_set)
        needs_clarification = customer_name is None
        return {
            "intent": INTENT_BALANCE_QUERY,
            "transcript": text,
            "customer_name": customer_name,
            "customer_exists": customer_exists,
            "amount": None,
            "transaction_type": None,
            "description": text,
            "confidence": "low" if needs_clarification else "high",
            "needs_clarification": needs_clarification,
            "needs_review": needs_clarification,
            "clarification": "Which customer's balance would you like to check?" if needs_clarification else None,
            "warnings": ["Customer name missing in balance query."] if needs_clarification else [],
        }

    # Stage 2: Transaction field extraction (never defaults unknown to credit)
    amount, amount_warning = _extract_amount(text)
    tx_type, type_warning = _extract_transaction_type(text, tokens, has_numeric_amount)
    customer_name = _extract_transaction_customer(text, known_customers)

    known_set = {c.lower() for c in (known_customers or [])}
    customer_exists = bool(customer_name and customer_name.lower() in known_set)

    warnings: list[str] = []
    if not customer_name:
        warnings.append("Customer name could not be identified clearly. Please enter the customer name.")
    if amount_warning:
        warnings.append(amount_warning)
    if type_warning:
        warnings.append(type_warning)

    needs_clarification = bool(warnings)
    if tx_type == "credit" and not needs_clarification:
        intent = INTENT_ADD_CREDIT
    elif tx_type == "payment" and not needs_clarification:
        intent = INTENT_RECORD_PAYMENT
    else:
        intent = INTENT_UNKNOWN

    return {
        "intent": intent,
        "transcript": text,
        "customer_name": customer_name,
        "customer_exists": customer_exists,
        "amount": amount,
        "transaction_type": tx_type,
        "description": text,
        "confidence": "low" if needs_clarification else "high",
        "needs_clarification": needs_clarification,
        "needs_review": needs_clarification,
        "clarification": " ".join(warnings) if warnings else None,
        "warnings": warnings,
    }
