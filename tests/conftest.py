import os

# Must be set before importing main, because main reads these at import time.
os.environ["LEAD_API_KEY"] = "test-key"
os.environ["DATABASE_URL"] = "sqlite://"  # main's own engine is never used in tests

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.engine import make_url
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine

from main import app, get_session

TEST_DATABASE_URL = os.getenv("TEST_DATABASE_URL", "sqlite://")


def make_test_engine():
    url = make_url(TEST_DATABASE_URL)
    if url.get_backend_name() == "sqlite":
        return create_engine(
            url,
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
    # The tests drop every table, so refuse anything that isn't a test database.
    if not (url.database or "").endswith("_test"):
        raise RuntimeError(
            "TEST_DATABASE_URL must point at a database whose name ends in '_test'"
        )
    return create_engine(url)


@pytest.fixture
def client():
    engine = make_test_engine()
    SQLModel.metadata.drop_all(engine)  # clears leftovers from a failed run
    SQLModel.metadata.create_all(engine)

    def override_get_session():
        with Session(engine) as session:
            yield session

    app.dependency_overrides[get_session] = override_get_session
    yield TestClient(app)
    app.dependency_overrides.clear()
    SQLModel.metadata.drop_all(engine)
    engine.dispose()