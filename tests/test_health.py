"""Tests for the health, home, and local transcription endpoints."""

from types import SimpleNamespace

from fastapi.testclient import TestClient

from app import main
from app.main import app

client = TestClient(app)


def test_health_endpoint() -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "app": "BharatVoice Ledger"}


def test_home_page_served() -> None:
    response = client.get("/")
    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]
    assert "BharatVoice Ledger" in response.text


def test_transcription_rejects_unsupported_format() -> None:
    response = client.post("/api/transcribe", content=b"words", headers={"content-type": "text/plain"})
    assert response.status_code == 415
    assert response.json()["detail"]["code"] == "unsupported_format"


def test_transcription_rejects_empty_audio() -> None:
    response = client.post("/api/transcribe", content=b"", headers={"content-type": "audio/webm"})
    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "no_audio"


def test_transcription_reports_model_download_failure(monkeypatch) -> None:
    def fail_to_load():
        raise OSError("offline")

    monkeypatch.setattr(main, "_get_model", fail_to_load)
    response = client.post("/api/transcribe", content=b"audio bytes", headers={"content-type": "audio/webm"})
    assert response.status_code == 503
    assert response.json()["detail"]["code"] == "model_download_failed"


def test_transcription_explains_missing_local_dependency(monkeypatch) -> None:
    def missing_dependency():
        raise ModuleNotFoundError("No module named 'faster_whisper'", name="faster_whisper")

    monkeypatch.setattr(main, "_get_model", missing_dependency)
    response = client.post("/api/transcribe", content=b"audio bytes", headers={"content-type": "audio/webm"})
    assert response.status_code == 503
    assert response.json()["detail"]["code"] == "dependency_missing"
    assert "pip install -r requirements.txt" in response.json()["detail"]["message"]


def test_transcription_reports_inference_failure(monkeypatch) -> None:
    class BrokenModel:
        def transcribe(self, *_args, **_kwargs):
            raise RuntimeError("bad audio")

    monkeypatch.setattr(main, "_get_model", lambda: BrokenModel())
    response = client.post("/api/transcribe", content=b"audio bytes", headers={"content-type": "audio/webm"})
    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "transcription_failed"


def test_transcription_returns_joined_transcript(monkeypatch) -> None:
    class FakeModel:
        def transcribe(self, *_args, **_kwargs):
            return iter([SimpleNamespace(text=" Hello "), SimpleNamespace(text="world.")]), SimpleNamespace(language="en")

    monkeypatch.setattr(main, "_get_model", lambda: FakeModel())
    response = client.post("/api/transcribe", content=b"audio bytes", headers={"content-type": "audio/webm"})
    assert response.status_code == 200
    assert response.json() == {"transcript": "Hello world.", "language": "en"}
