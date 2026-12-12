"""Standalone SQLAlchemy engine, chunking, and dialect-aware upsert helpers for ETL."""

from collections.abc import Iterator, Sequence

from sqlalchemy import create_engine
from sqlalchemy.dialects import postgresql, sqlite
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.sql import Insert

from etl.common.config import get_etl_settings


def iter_chunks[T](items: Sequence[T], chunk_size: int = 500) -> Iterator[Sequence[T]]:
    """Yield fixed-size slices to bound SQL bind parameters and memory per batch."""
    size = max(1, chunk_size)
    for start in range(0, len(items), size):
        yield items[start : start + size]


def create_etl_engine(database_url: str | None = None) -> Engine:
    """Create a SQLAlchemy engine for standalone ETL executions."""
    url = database_url or get_etl_settings().sqlalchemy_database_url
    connect_args: dict[str, object] = {}
    if url.startswith("sqlite"):
        connect_args["check_same_thread"] = False
    return create_engine(url, pool_pre_ping=True, future=True, connect_args=connect_args)


def get_etl_session_factory(engine: Engine | None = None) -> sessionmaker[Session]:
    """Return a configured sessionmaker bound to the provided or default engine."""
    bound_engine = engine or create_etl_engine()
    return sessionmaker(bind=bound_engine, autoflush=False, autocommit=False, expire_on_commit=False)


def build_upsert_statement(dialect_name: str, table) -> Insert:
    """Return a dialect-specific insert builder supporting ON CONFLICT upserts."""
    if dialect_name == "postgresql":
        return postgresql.insert(table)
    if dialect_name == "sqlite":
        return sqlite.insert(table)
    raise ValueError(f"Unsupported database dialect for upserts: {dialect_name}")
