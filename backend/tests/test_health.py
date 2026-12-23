"""Tests for the Phase 0 health endpoint and baseline API configuration."""

from fastapi.testclient import TestClient
import pytest
from pydantic import ValidationError

from app.core.config import Settings
from app.main import create_app


def test_health_endpoint_returns_ok() -> None:
    app = create_app(Settings(environment="test"))
    client = TestClient(app)

    response = client.get("/api/health")

    assert response.status_code == 200
    assert response.headers.get("x-content-type-options") == "nosniff"
    assert response.headers.get("x-frame-options") == "DENY"
    assert response.headers.get("referrer-policy") == "no-referrer"
    assert response.json() == {
        "status": "ok",
        "service": "WebNovel Reader API",
        "version": "0.1.0",
        "environment": "test",
    }


def test_cors_allows_configured_local_origin() -> None:
    app = create_app(Settings(cors_origins=["http://127.0.0.1:5173"]))
    client = TestClient(app)

    response = client.get("/api/health", headers={"Origin": "http://127.0.0.1:5173"})

    assert response.status_code == 200
    assert response.headers.get("access-control-allow-origin") == "http://127.0.0.1:5173"


def test_cors_rejects_unlisted_origin() -> None:
    app = create_app(Settings(cors_origins=["http://127.0.0.1:5173"]))
    client = TestClient(app)

    response = client.get("/api/health", headers={"Origin": "https://evil.example"})

    assert response.status_code == 200
    assert "access-control-allow-origin" not in response.headers


def test_settings_reject_wildcard_cors_origin() -> None:
    with pytest.raises(ValidationError):
        Settings(cors_origins=["*"])


def test_unhandled_exception_does_not_leak_stack_trace() -> None:
    app = create_app(Settings(environment="production"))

    @app.get("/api/test-boom")
    def boom() -> None:
        raise RuntimeError("secret internal failure")

    client = TestClient(app, raise_server_exceptions=False)
    response = client.get("/api/test-boom")

    assert response.status_code == 500
    assert response.json() == {"detail": "An unexpected internal error occurred."}
    assert "secret internal failure" not in response.text
    assert "Traceback" not in response.text
