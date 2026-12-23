import os
import tempfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from app.core.limiter import limiter
from app.database.session import Base, get_db
from app.main import create_app
import app.models  # noqa: F401


@pytest.fixture(scope="function")
def db_session_factory():
    """Provide an isolated database session factory for each test."""
    test_db_url = os.environ.get("TEST_DATABASE_URL")
    temp_dir = None

    if test_db_url:
        engine = create_engine(test_db_url, pool_pre_ping=True)
        Base.metadata.drop_all(bind=engine)
        Base.metadata.create_all(bind=engine)
    else:
        temp_dir = tempfile.TemporaryDirectory()
        db_path = Path(temp_dir.name) / "test_schemaguard.db"
        engine = create_engine(
            f"sqlite:///{db_path}",
            connect_args={"check_same_thread": False},
        )

        @event.listens_for(engine, "connect")
        def _enable_fk(dbapi_conn, _record):
            cursor = dbapi_conn.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

        Base.metadata.create_all(bind=engine)

    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    try:
        yield TestingSessionLocal
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()
        if temp_dir is not None:
            temp_dir.cleanup()


@pytest.fixture(scope="function")
def client(db_session_factory):
    """FastAPI TestClient wired to the isolated test database."""
    limiter.reset()
    app = create_app()

    def _override_get_db():
        db = db_session_factory()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = _override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
