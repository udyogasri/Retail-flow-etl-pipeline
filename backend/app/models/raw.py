"""ORM models for the 'raw' landing schema."""

import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Index, Integer, String, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, BigIntPK, JSONBType


class RawRecordMixin:
    """Common lineage and immutable raw payload fields."""

    id: Mapped[BigIntPK]
    run_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("operations.pipeline_runs.run_id", ondelete="CASCADE"),
        nullable=False,
    )
    source_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("operations.data_sources.id", ondelete="SET NULL"),
        nullable=True,
    )
    source_name: Mapped[str] = mapped_column(String(255), nullable=False)
    source_type: Mapped[str] = mapped_column(String(32), nullable=False)
    source_row_number: Mapped[int | None] = mapped_column(Integer, nullable=True)
    source_record_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    raw_payload: Mapped[dict] = mapped_column(JSONBType, nullable=False)
    record_status: Mapped[str] = mapped_column(String(32), default="extracted", nullable=False)
    extracted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class RawOrder(Base, RawRecordMixin):
    """Immutable raw order records."""

    __tablename__ = "raw_orders"
    __table_args__ = (
        Index("ix_raw_orders_run_id", "run_id"),
        Index("ix_raw_orders_extracted_at", "extracted_at"),
        Index("ix_raw_orders_source_hash", "source_record_hash"),
        {"schema": "raw"},
    )


class RawCustomer(Base, RawRecordMixin):
    """Immutable raw customer records."""

    __tablename__ = "raw_customers"
    __table_args__ = (
        Index("ix_raw_customers_run_id", "run_id"),
        Index("ix_raw_customers_extracted_at", "extracted_at"),
        Index("ix_raw_customers_source_hash", "source_record_hash"),
        {"schema": "raw"},
    )


class RawProduct(Base, RawRecordMixin):
    """Immutable raw product records."""

    __tablename__ = "raw_products"
    __table_args__ = (
        Index("ix_raw_products_run_id", "run_id"),
        Index("ix_raw_products_extracted_at", "extracted_at"),
        Index("ix_raw_products_source_hash", "source_record_hash"),
        {"schema": "raw"},
    )
