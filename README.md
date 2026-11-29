# BharatVoice Ledger

A voice-first digital khata (credit and payment ledger) for small Indian kirana shopkeepers.

> **Theme:** Livelihoods and small business  
> **Primary Demonstration Language:** Telugu-English (`te-IN`), with English India (`en-IN`) fallback.

---

## Product Overview

Small kirana shopkeepers often track customer credit (*udhaar / baaki*) and repayments in paper notebooks. BharatVoice Ledger streamlines daily bookkeeping with a responsive four-screen web application (**Overview**, **Voice Khata**, **Customers**, and **Transactions**):

- **Overview:** Real-time totals for outstanding credit, payments received, customer count, transaction count, and recent activity.
- **Voice Khata:** Speak a Telugu, Roman Telugu, or English command, review parsed fields on a confirmation card or view a read-only balance lookup, and hear the response spoken aloud.
- **Customers:** Search customers, check outstanding balances and last transaction dates, and open each customer's full transaction history.
- **Transactions:** Browse and filter confirmed credit and payment entries by type or customer/note search.

## Voice Interaction Flow

```text
SPEAK -> TRANSCRIBE -> CLASSIFY INTENT -> PARSE -> REVIEW -> CONFIRM -> SAVE -> UPDATED BALANCE -> SPOKEN RESPONSE
```

1. Tap **Tap to Speak** (default `te-IN`, or switch to `en-IN`) or enter text manually.
2. Browser `SpeechRecognition` captures the transcript into an editable text area.
3. The backend (`POST /api/parse`) first classifies the intent:
   - `ADD_CREDIT`
   - `RECORD_PAYMENT`
   - `BALANCE_QUERY`
   - `UNKNOWN_OR_AMBIGUOUS`
4. **Balance enquiries** execute a read-only lookup and show a Balance Response Card (customer name, outstanding amount, total credit, total payments, transaction count, and recent entries) without ever opening a confirmation form or modifying SQLite.
5. **Credit and payment entries** open an editable **Confirm Transaction** card. Ambiguous inputs highlight only the missing or conflicting fields. Nothing is saved until you click **Confirm & Save** (`POST /api/transactions`), which writes atomically to SQLite with duplicate `request_id` protection.
6. The updated balance is displayed and spoken aloud via `window.speechSynthesis` (selecting a Telugu voice when available, otherwise `en-IN`).

## Supported Spoken Command Examples

**Add Credit (`ADD_CREDIT`):**
- `"రమేష్ అకౌంట్లో ₹500 యాడ్ చేయు."`
- `"రమేష్కు ₹500 బాకీగా రాయండి."`
- `"Ramesh account lo 500 add cheyyi."`
- `"Suresh 500 baaki ga raayi."`
- `"Ramesh ki 500 rupees udhaar add cheyyi."`
- `"Add ₹500 credit for Ramesh."`

**Record Payment (`RECORD_PAYMENT`):**
- `"రమేష్ ₹200 చెల్లించాడు."`
- `"రమేష్ 200 రూపాయలు ఇచ్చాడు."`
- `"Ramesh 200 chellinchadu."`
- `"Ramesh 200 rupees payment chesadu."`
- `"Ramesh paid 200 rupees."`

**Balance Enquiry (`BALANCE_QUERY` — read-only):**
- `"రమేష్ ఎంత బాకీ ఉన్నాడు?"`
- `"రమేష్ ఖాతాలో ఎంత బాకీ ఉంది?"`
- `"Ramesh account lo entha undi?"`
- `"Ramesh entha baki unnadu?"`
- `"How much does Ramesh owe?"`

## Architecture & Dependencies

- **Backend:** Python + FastAPI ([app/main.py](file:///c:/Users/TEJAS/code/voice%20ledge/app/main.py))
- **Database:** Built-in Python `sqlite3` ([app/db.py](file:///c:/Users/TEJAS/code/voice%20ledge/app/db.py)) with persistent `customers` and `transactions` tables (`total credit - total payments`)
- **Intent & Rule Engine:** Deterministic multilingual Python parser ([app/parser.py](file:///c:/Users/TEJAS/code/voice%20ledge/app/parser.py)) — zero paid APIs or LLMs
- **Frontend:** Vanilla HTML, CSS, and JavaScript ([app/static/](file:///c:/Users/TEJAS/code/voice%20ledge/app/static/)) served directly by FastAPI
- **Dependencies:** `fastapi`, `uvicorn[standard]`, `pytest`, `httpx` (no `.env` file or secret keys required)

### Browser Speech Recognition & Limitations

- Voice capture uses `window.SpeechRecognition || window.webkitSpeechRecognition` (supported in Chrome and Edge).
- **Internet Dependency:** Browser speech recognition typically relies on the browser vendor's speech service and may require an active internet connection. It is not guaranteed to work offline.
- Manual transcript entry and editing are always available as a fallback.
- Only Telugu (`te-IN`), Roman Telugu, and English (`en-IN`) command patterns documented above are supported; other Indian languages are not claimed.

## Database & Docker Setup

SQLite stores data in `DATABASE_PATH` (default `data/ledger.db` locally, `/app/data/ledger.db` in Docker via the `ledger_data` named volume).

### Run with Docker Compose

```powershell
docker compose up --build
```

- Web App: http://localhost:8000/
- Health Endpoint: http://localhost:8000/health

Stop the container (database volume is preserved):

```powershell
docker compose down
```

### Run Locally on Windows (PowerShell)

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

Open http://127.0.0.1:8000/ in Chrome or Edge.

## Testing

```powershell
.\.venv\Scripts\python.exe -m py_compile app\main.py app\db.py app\parser.py
.\.venv\Scripts\python.exe -m pytest -v
node --check app\static\app.js
```
