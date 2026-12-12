"""Pytest fixtures providing isolated test database and FastAPI TestClient instances."""

import os
import sys
from collections.abc import Generator
from datetime import date
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

ROOT_DIR = Path(__file__).resolve().parents[1]
BACKEND_DIR = ROOT_DIR / "backend"
for path in (str(ROOT_DIR), str(BACKEND_DIR)):
    if path not in sys.path:
        sys.path.insert(0, path)

from app.core.database import get_db  # noqa: E402
from app.main import create_app  # noqa: E402
from app.models import Base  # noqa: E402
from database.seed import seed_dim_date, seed_pipelines  # noqa: E402

SCHEMA_MAP = {
    "raw": None,
    "staging": None,
    "analytics": None,
    "operations": None,
}


def _configure_sqlite_fk(dbapi_connection, _connection_record) -> None:
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()


@pytest.fixture(scope="session")
def test_engine(tmp_path_factory: pytest.TempPathFactory) -> Generator[Engine, None, None]:
    """Build an isolated test engine (PostgreSQL via TEST_DATABASE_URL or temp SQLite)."""
    pg_url = os.getenv("TEST_DATABASE_URL")
    if pg_url:
        engine = create_engine(pg_url, pool_pre_ping=True, future=True)
        with engine.begin() as conn:
            for schema in ("raw", "staging", "analytics", "operations"):
                conn.execute(text(f"CREATE SCHEMA IF NOT EXISTS {schema}"))
        Base.metadata.drop_all(bind=engine)
        Base.metadata.create_all(bind=engine)
        yield engine
        Base.metadata.drop_all(bind=engine)
        engine.dispose()
    else:
        db_file = tmp_path_factory.mktemp("db") / "retailflow_test.sqlite"
        base_engine = create_engine(
            f"sqlite:///{db_file}",
            connect_args={"check_same_thread": False},
            future=True,
        )
        event.listen(base_engine, "connect", _configure_sqlite_fk)
        engine = base_engine.execution_options(schema_translate_map=SCHEMA_MAP)
        Base.metadata.create_all(bind=engine)
        yield engine
        Base.metadata.drop_all(bind=engine)
        base_engine.dispose()


@pytest.fixture()
def test_session_factory(test_engine: Engine) -> sessionmaker[Session]:
    """Provide a sessionmaker bound to the isolated test engine (SQLite or PostgreSQL)."""
    return sessionmaker(
        bind=test_engine,
        autoflush=False,
        autocommit=False,
        expire_on_commit=False,
    )


@pytest.fixture()
def db_session(test_engine: Engine) -> Generator[Session, None, None]:
    """Provide a clean transactional database session per test."""
    # Reset tables deterministically between tests without touching dev/prod DBs.
    with test_engine.begin() as conn:
        for table in reversed(Base.metadata.sorted_tables):
            conn.execute(table.delete())

    testing_session_local = sessionmaker(bind=test_engine, autoflush=False, autocommit=False, expire_on_commit=False)
    session = testing_session_local()
    try:
        seed_dim_date(session, start_date=date(2024, 1, 1), end_date=date(2027, 12, 31))
        seed_pipelines(session)
        yield session
    finally:
        session.close()


@pytest.fixture()
def client(db_session: Session) -> Generator[TestClient, None, None]:
    """FastAPI TestClient wired to the isolated test session."""
    app = create_app()

    def _override_get_db() -> Generator[Session, None, None]:
        yield db_session

    app.dependency_overrides[get_db] = _override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
