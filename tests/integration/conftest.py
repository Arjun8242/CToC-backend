import os
from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.engine import make_url
from sqlalchemy.schema import CreateSchema, DropSchema

from app.main import app


@pytest.fixture
def api_key(monkeypatch):
    key = "synthetic-integration-key"
    monkeypatch.setenv("API_KEY", key)
    return key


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
def client(database, api_key):
    with TestClient(app, headers={"Authorization": f"Bearer {api_key}"}) as test_client:
        yield test_client
