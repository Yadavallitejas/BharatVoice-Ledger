# BharatVoice Ledger

A 100% free, local-first shopkeeper voice ledger MVP (FastAPI + vanilla HTML/CSS/JS).

> **Current Status (Milestone 1):** Minimal FastAPI backend, home screen (`/`), health endpoint (`/health`), and Docker Compose setup. Speech recognition and SQLite ledger will be added in subsequent milestones.

## Prerequisites (Windows)

- **Python 3.11+** (via `py` launcher or `python` on PATH)
- **Docker Desktop for Windows** (for Docker Compose judging)
- No `.env` file, API keys, or paid services are required.

## Run with Docker Compose (Recommended for Judging)

Make sure Docker Desktop is running, then from the project root in PowerShell:

```powershell
docker compose up --build
```

Verify the app:
- Home screen: http://localhost:8000/
- Health endpoint: http://localhost:8000/health

Stop the container:

```powershell
docker compose down
```

## Run Locally on Windows (PowerShell)

1. Create and activate a virtual environment:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
```

2. Install dependencies:

```powershell
pip install -r requirements.txt
```

3. Start the FastAPI server:

```powershell
uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

4. Verify in your browser or PowerShell:
- Home screen: http://127.0.0.1:8000/
- Health check:

```powershell
Invoke-RestMethod http://127.0.0.1:8000/health
```

## Run Tests

With the virtual environment activated:

```powershell
pytest
```
