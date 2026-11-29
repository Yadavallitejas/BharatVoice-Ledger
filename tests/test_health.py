"""Tests for health endpoint and application shell HTML rendering."""

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health_endpoint() -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "app": "BharatVoice Ledger"}


def test_home_page_renders_application_views() -> None:
    response = client.get("/")
    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]
    html = response.text
    assert "BharatVoice" in html
    for view_id in ("view-overview", "view-voice", "view-customers", "view-transactions"):
        assert view_id in html
