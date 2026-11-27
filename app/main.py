"""FastAPI application entry point for BharatVoice Ledger."""

from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"

app = FastAPI(
    title="BharatVoice Ledger",
    description="Local voice-first shopkeeper ledger MVP.",
    version="0.1.0",
)

app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


@app.get("/health")
def health_check() -> dict[str, str]:
    """Return service health status."""
    return {"status": "ok", "app": "BharatVoice Ledger"}


@app.get("/", include_in_schema=False)
def home() -> FileResponse:
    """Serve the BharatVoice Ledger home screen."""
    return FileResponse(STATIC_DIR / "index.html")
