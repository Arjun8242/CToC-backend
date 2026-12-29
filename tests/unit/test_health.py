import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.main import app


@pytest.fixture(autouse=True)
def redis_url(monkeypatch):
    monkeypatch.setenv("REDIS_URL", "redis://127.0.0.1:1/0")


def test_health_is_public_liveness(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://127.0.0.1:1/unused")
    monkeypatch.setenv("API_KEY", "synthetic-test-key")

    with TestClient(app) as client:
        response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"data": {"status": "ok"}}


def test_startup_rejects_invalid_database_url_without_echoing_it(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "invalid-synthetic-connection-string")
    monkeypatch.setenv("API_KEY", "synthetic-test-key")

    with pytest.raises(ValidationError, match="DATABASE_URL must be") as error:
        with TestClient(app):
            pytest.fail("Startup accepted an invalid database URL")

    assert "invalid-synthetic-connection-string" not in str(error.value)
