"""Shared SQLAlchemy base, column types, and timestamp mixins."""

from datetime import datetime
from typing import Annotated

from sqlalchemy import JSON, BigInteger, DateTime, Integer, Text, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    """Declarative base for all RetailFlow warehouse and operational models."""


BigIntPK = Annotated[
    int,
    mapped_column(
        BigInteger().with_variant(Integer(), "sqlite"),
        primary_key=True,
        autoincrement=True,
    ),
]

BigIntCol = BigInteger().with_variant(Integer(), "sqlite")
JSONBType = JSON().with_variant(JSONB(astext_type=Text()), "postgresql")


class TimestampMixin:
    """Standard audit timestamp columns."""

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )
