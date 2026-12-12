"""Pydantic schemas for warehouse and operational analytics endpoints."""

from datetime import date
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel


class AnalyticsOverview(BaseModel):
    """Combined executive warehouse and pipeline operational KPIs."""

    total_revenue: Decimal
    gross_revenue: Decimal
    total_profit: Decimal
    total_orders: int
    total_line_items: int
    average_order_value: Decimal
    total_customers: int
    total_products: int

    total_pipelines: int
    active_pipelines: int
    total_executions: int
    successful_executions: int
    failed_executions: int
    partial_success_executions: int
    records_processed: int
    records_rejected: int
    average_execution_seconds: Decimal


class RevenueTrendPoint(BaseModel):
    """Time-series sales revenue bucket (daily or monthly)."""

    period: str
    order_count: int
    units_sold: int
    gross_revenue: Decimal
    net_revenue: Decimal
    profit_amount: Decimal
    average_order_value: Decimal


class CategoryRevenuePoint(BaseModel):
    """Category breakdown of revenue and units."""

    category: str
    order_count: int
    units_sold: int
    net_revenue: Decimal
    profit_amount: Decimal


class ChannelRevenuePoint(BaseModel):
    """Sales channel revenue distribution."""

    sales_channel: str
    order_count: int
    net_revenue: Decimal


class RevenueAnalytics(BaseModel):
    """Revenue trends alongside category and channel breakdowns."""

    granularity: Literal["daily", "monthly"]
    trend: list[RevenueTrendPoint]
    by_category: list[CategoryRevenuePoint]
    by_channel: list[ChannelRevenuePoint]


class ProductAnalyticsItem(BaseModel):
    """Top product performance metrics."""

    product_key: int
    product_id: str
    product_name: str
    category: str
    brand: str | None
    unit_price: Decimal
    unit_cost: Decimal
    units_sold: int
    order_count: int
    net_revenue: Decimal
    profit_amount: Decimal


class CustomerAnalyticsItem(BaseModel):
    """Top customer purchasing metrics."""

    customer_key: int
    customer_id: str
    full_name: str
    email: str
    country: str
    segment: str | None
    order_count: int
    units_purchased: int
    lifetime_revenue: Decimal
    average_order_value: Decimal
    last_order_date: date | None
