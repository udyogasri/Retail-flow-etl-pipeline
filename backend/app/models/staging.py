"""ORM models for the 'staging' cleaned layer."""

import uuid
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, BigIntPK, TimestampMixin


class StgCustomer(Base, TimestampMixin):
    """Cleaned and standardized customer staging table."""

    __tablename__ = "stg_customers"
    __table_args__ = (
        Index("ix_stg_customers_email", "email"),
        Index("ix_stg_customers_source_updated_at", "source_updated_at"),
        {"schema": "staging"},
    )

    id: Mapped[BigIntPK]
    customer_id: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    first_name: Mapped[str | None] = mapped_column(String(100), nullable=True)
    last_name: Mapped[str | None] = mapped_column(String(100), nullable=True)
    full_name: Mapped[str] = mapped_column(String(200), nullable=False)
    email: Mapped[str] = mapped_column(String(255), nullable=False)
    phone: Mapped[str | None] = mapped_column(String(50), nullable=True)
    city: Mapped[str | None] = mapped_column(String(100), nullable=True)
    state: Mapped[str | None] = mapped_column(String(100), nullable=True)
    country: Mapped[str] = mapped_column(String(100), default="Unknown", nullable=False)
    segment: Mapped[str | None] = mapped_column(String(50), nullable=True)
    source_updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    record_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    last_run_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("operations.pipeline_runs.run_id", ondelete="SET NULL"),
        nullable=True,
    )
    source_name: Mapped[str] = mapped_column(String(255), nullable=False)


class StgProduct(Base, TimestampMixin):
    """Cleaned and standardized product staging table."""

    __tablename__ = "stg_products"
    __table_args__ = (
        CheckConstraint("unit_price >= 0", name="ck_stg_products_unit_price_nonneg"),
        CheckConstraint("unit_cost >= 0", name="ck_stg_products_unit_cost_nonneg"),
        Index("ix_stg_products_category", "category"),
        Index("ix_stg_products_source_updated_at", "source_updated_at"),
        {"schema": "staging"},
    )

    id: Mapped[BigIntPK]
    product_id: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    product_name: Mapped[str] = mapped_column(String(255), nullable=False)
    category: Mapped[str] = mapped_column(String(100), nullable=False)
    subcategory: Mapped[str | None] = mapped_column(String(100), nullable=True)
    brand: Mapped[str | None] = mapped_column(String(100), nullable=True)
    unit_price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    unit_cost: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    source_updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    record_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    last_run_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("operations.pipeline_runs.run_id", ondelete="SET NULL"),
        nullable=True,
    )
    source_name: Mapped[str] = mapped_column(String(255), nullable=False)


class StgOrder(Base, TimestampMixin):
    """Cleaned and standardized sales order line staging table."""

    __tablename__ = "stg_orders"
    __table_args__ = (
        CheckConstraint("quantity > 0", name="ck_stg_orders_quantity_pos"),
        CheckConstraint("unit_price >= 0", name="ck_stg_orders_unit_price_nonneg"),
        CheckConstraint("discount_amount >= 0", name="ck_stg_orders_discount_nonneg"),
        CheckConstraint("tax_amount >= 0", name="ck_stg_orders_tax_nonneg"),
        CheckConstraint("total_amount >= 0", name="ck_stg_orders_total_nonneg"),
        Index("ix_stg_orders_order_id", "order_id"),
        Index("ix_stg_orders_customer_id", "customer_id"),
        Index("ix_stg_orders_product_id", "product_id"),
        Index("ix_stg_orders_order_date", "order_date"),
        Index("ix_stg_orders_source_updated_at", "source_updated_at"),
        {"schema": "staging"},
    )

    id: Mapped[BigIntPK]
    order_line_key: Mapped[str] = mapped_column(String(128), unique=True, nullable=False)
    order_id: Mapped[str] = mapped_column(String(64), nullable=False)
    customer_id: Mapped[str] = mapped_column(String(64), nullable=False)
    product_id: Mapped[str] = mapped_column(String(64), nullable=False)
    order_timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    order_date: Mapped[date] = mapped_column(Date, nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    unit_price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    discount_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=0, nullable=False)
    tax_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=0, nullable=False)
    total_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    currency: Mapped[str] = mapped_column(String(10), default="USD", nullable=False)
    order_status: Mapped[str] = mapped_column(String(32), nullable=False)
    payment_method: Mapped[str | None] = mapped_column(String(50), nullable=True)
    sales_channel: Mapped[str] = mapped_column(String(50), default="web", nullable=False)
    source_updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    record_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    last_run_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("operations.pipeline_runs.run_id", ondelete="SET NULL"),
        nullable=True,
    )
    source_name: Mapped[str] = mapped_column(String(255), nullable=False)
