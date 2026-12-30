import os
import secrets
from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.engine import make_url
from sqlalchemy.schema import CreateSchema, DropSchema

from app.main import app


@pytest.fixture(autouse=True)
def quota(monkeypatch):
    url = os.getenv("TEST_REDIS_URL")
    if not url:
        pytest.skip("Set TEST_REDIS_URL to run integration tests")
    monkeypatch.setenv("REDIS_URL", url)
    monkeypatch.setenv("WRITE_LIMIT", "10000")
    monkeypatch.setenv("WRITE_WINDOW_SECONDS", "60")
    monkeypatch.setattr("app.limiter.STORE_ID", uuid4().hex)


@pytest.fixture
def access_token(database, monkeypatch):
    monkeypatch.setenv("JWT_SECRET", secrets.token_hex(32))
    with TestClient(app) as client:
        response = client.post("/api/v1/auth/token")
        assert response.headers["Cache-Control"] == "no-store"
        return response.json()["data"]["access_token"]


@pytest.fixture
def database(monkeypatch):
    test_database_url = os.getenv("TEST_DATABASE_URL")
    if not test_database_url:
        pytest.skip("Set TEST_DATABASE_URL to run PostgreSQL integration tests")

    url = make_url(test_database_url)
    schema = f"test_orders_{uuid4().hex}"
    scoped_url = url.update_query_dict({"options": f"-csearch_path={schema}"})
    monkeypatch.setenv("DATABASE_URL", scoped_url.render_as_string(hide_password=False))

    admin = create_engine(url)
    engine = create_engine(scoped_url)
    try:
        with admin.begin() as connection:
            connection.execute(CreateSchema(schema))
        try:
            command.upgrade(Config("alembic.ini"), "head")
            yield engine
        finally:
            engine.dispose()
            with admin.begin() as connection:
                connection.execute(DropSchema(schema, cascade=True))
    finally:
        admin.dispose()


@pytest.fixture
def client(database, access_token):
    with TestClient(
        app, headers={"Authorization": f"Bearer {access_token}"}
    ) as test_client:
        yield test_client


@pytest.fixture
def payload():
    return {
        "customer": {"name": "Demo Buyer", "email": "buyer@example.com"},
        "items": [
            {"product": "Black tee", "quantity": 2, "unit_price_paise": 79_900},
            {"product": "Denim jeans", "quantity": 1, "unit_price_paise": 149_900},
        ],
    }
