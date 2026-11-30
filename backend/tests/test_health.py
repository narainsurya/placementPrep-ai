from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health_check_returns_ok() -> None:
    response = client.get("/api/health")
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ok"
    assert payload["app"] == "PlacementPrep AI"
    assert "environment" in payload


def test_cors_allows_configured_frontend_origin() -> None:
    response = client.get(
        "/api/health",
        headers={"Origin": "http://localhost:5173"},
    )
    assert response.status_code == 200
    assert response.headers.get("access-control-allow-origin") == "http://localhost:5173"


def test_cors_blocks_untrusted_origin() -> None:
    response = client.get(
        "/api/health",
        headers={"Origin": "https://untrusted-site.example.com"},
    )
    assert response.status_code == 200
    assert "access-control-allow-origin" not in response.headers

