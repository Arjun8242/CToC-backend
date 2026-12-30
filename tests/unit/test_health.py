import secrets

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.main import app


@pytest.fixture(autouse=True)
def redis_url(monkeypatch):
    monkeypatch.setenv("REDIS_URL", "redis://127.0.0.1:1/0")


def test_health_is_public_liveness(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://127.0.0.1:1/unused")
    monkeypatch.setenv("JWT_SECRET", secrets.token_hex(32))

    with TestClient(app) as client:
        response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"data": {"status": "ok"}}


def test_startup_rejects_invalid_database_url_without_echoing_it(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "invalid-synthetic-connection-string")
    monkeypatch.setenv("JWT_SECRET", secrets.token_hex(32))

    with pytest.raises(ValidationError, match="DATABASE_URL must be") as error:
        with TestClient(app):
            pytest.fail("Startup accepted an invalid database URL")

    assert "invalid-synthetic-connection-string" not in str(error.value)


def test_invalid_demo_tokens(monkeypatch):
    from uuid import uuid4

    import jwt

    secret = secrets.token_hex(32)
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://127.0.0.1:1/unused")
    monkeypatch.setenv("JWT_SECRET", secret)
    claims = {"sub": str(uuid4()), "iat": 1, "exp": 4102444800}
    tokens = [
        secret,
        jwt.encode(claims | {"exp": 2}, secret),
        jwt.encode(claims, secrets.token_hex(32)),
        jwt.encode({"sub": claims["sub"], "iat": 1}, secret),
    ]
    with TestClient(app) as client:
        for token in tokens:
            response = client.get(
                "/api/v1/orders", headers={"Authorization": f"Bearer {token}"}
            )
            assert response.status_code == 401
            assert response.headers["WWW-Authenticate"] == "Bearer"
