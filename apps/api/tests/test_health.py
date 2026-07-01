"""Smoke tests for the API scaffolding. Run with: pytest"""
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_liveness_health() -> None:
    res = client.get("/health")
    assert res.status_code == 200
    assert res.json()["status"] == "ok"


def test_v1_health_envelope() -> None:
    res = client.get("/api/v1/health")
    assert res.status_code == 200
    body = res.json()
    # status is 'ok' if DB reachable, otherwise 'degraded' — both are valid here
    assert body["status"] in {"ok", "degraded"}
    assert body["service"]
    assert "database" in body["dependencies"]


def test_error_envelope_on_unknown_route() -> None:
    res = client.get("/api/v1/does-not-exist")
    assert res.status_code == 404
    assert "error" in res.json()
    assert res.json()["error"]["code"] == "http_404"
