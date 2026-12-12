"""ORM models for the 'analytics' star-schema warehouse."""

import uuid
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    SmallInteger,
    String,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, BigIntCol, BigIntPK, TimestampMixin


class DimDate(Base):
    """Calendar dimension table keyed by YYYYMMDD integer."""

    __tablename__ = "dim_date"
    __table_args__ = {"schema": "analytics"}

    date_key: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=False)
    full_date: Mapped[date] = mapped_column(Date, unique=True, nullable=False, index=True)
    year: Mapped[int] = mapped_column(SmallInteger, nullable=False, index=True)
    quarter: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    month: Mapped[int] = mapped_column(SmallInteger, nullable=False, index=True)
    month_name: Mapped[str] = mapped_column(String(20), nullable=False)
    week_of_year: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    day_of_month: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    day_of_week: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    day_name: Mapped[str] = mapped_column(String(20), nullable=False)
    is_weekend: Mapped[bool] = mapped_column(Boolean, nullable=False)


class DimCustomer(Base, TimestampMixin):
    """Type-1 SCD customer dimension."""

    __tablename__ = "dim_customer"
    __table_args__ = (
        Index("ix_dim_customer_country_segment", "country", "segment"),
        {"schema": "analytics"},
    )

    customer_key: Mapped[BigIntPK]
    customer_id: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    full_name: Mapped[str] = mapped_column(String(200), nullable=False)
    email: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    phone: Mapped[str | None] = mapped_column(String(50), nullable=True)
    city: Mapped[str | None] = mapped_column(String(100), nullable=True)
    state: Mapped[str | None] = mapped_column(String(100), nullable=True)
    country: Mapped[str] = mapped_column(String(100), nullable=False, default="Unknown")
    segment: Mapped[str | None] = mapped_column(String(50), nullable=True)
    first_seen_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    record_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    last_run_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("operations.pipeline_runs.run_id", ondelete="SET NULL"),
        nullable=True,
    )

    sales: Mapped[list["FactSales"]] = relationship(back_populates="customer")


class DimProduct(Base, TimestampMixin):
    """Type-1 SCD product dimension."""

    __tablename__ = "dim_product"
    __table_args__ = (
        Index("ix_dim_product_category", "category"),
        {"schema": "analytics"},
    )

    product_key: Mapped[BigIntPK]
    product_id: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    product_name: Mapped[str] = mapped_column(String(255), nullable=False)
    category: Mapped[str] = mapped_column(String(100), nullable=False)
    subcategory: Mapped[str | None] = mapped_column(String(100), nullable=True)
    brand: Mapped[str | None] = mapped_column(String(100), nullable=True)
    unit_price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    unit_cost: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    margin_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    record_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    last_run_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("operations.pipeline_runs.run_id", ondelete="SET NULL"),
        nullable=True,
    )

    sales: Mapped[list["FactSales"]] = relationship(back_populates="product")


class FactSales(Base, TimestampMixin):
    """Transaction-grain sales fact table."""

    __tablename__ = "fact_sales"
    __table_args__ = (
        Index("ix_fact_sales_date_key", "date_key"),
        Index("ix_fact_sales_customer_key", "customer_key"),
        Index("ix_fact_sales_product_key", "product_key"),
        Index("ix_fact_sales_order_id", "order_id"),
        Index("ix_fact_sales_order_timestamp", "order_timestamp"),
        Index("ix_fact_sales_status", "order_status"),
        {"schema": "analytics"},
    )

    sales_key: Mapped[BigIntPK]
    order_line_key: Mapped[str] = mapped_column(String(128), unique=True, nullable=False)
    order_id: Mapped[str] = mapped_column(String(64), nullable=False)
    date_key: Mapped[int] = mapped_column(
        Integer, ForeignKey("analytics.dim_date.date_key", ondelete="RESTRICT"), nullable=False
    )
    customer_key: Mapped[int] = mapped_column(
        BigIntCol,
        ForeignKey("analytics.dim_customer.customer_key", ondelete="RESTRICT"),
        nullable=False,
    )
    product_key: Mapped[int] = mapped_column(
        BigIntCol,
        ForeignKey("analytics.dim_product.product_key", ondelete="RESTRICT"),
        nullable=False,
    )
    order_timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    unit_price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    discount_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=0, nullable=False)
    tax_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=0, nullable=False)
    gross_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    net_revenue: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    cost_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    profit_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    order_status: Mapped[str] = mapped_column(String(32), nullable=False)
    sales_channel: Mapped[str] = mapped_column(String(50), default="web", nullable=False)
    payment_method: Mapped[str | None] = mapped_column(String(50), nullable=True)
    source_name: Mapped[str] = mapped_column(String(255), nullable=False)
    record_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    last_run_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("operations.pipeline_runs.run_id", ondelete="SET NULL"),
        nullable=True,
    )

    date_dim: Mapped["DimDate"] = relationship()
    customer: Mapped["DimCustomer"] = relationship(back_populates="sales")
    product: Mapped["DimProduct"] = relationship(back_populates="sales")
