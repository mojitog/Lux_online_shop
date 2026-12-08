import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "sqlite://")
    monkeypatch.setenv("JWT_SECRET", "test-signing-key-only-used-by-the-test-suite")

    from lux_online_shop import database, dependencies
    from lux_online_shop.api import app

    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    monkeypatch.setattr(database, "engine", engine)
    monkeypatch.setattr(
        dependencies, "SessionLocal", sessionmaker(bind=engine, expire_on_commit=False)
    )

    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        engine.dispose()
