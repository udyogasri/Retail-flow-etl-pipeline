"""Analytics REST API endpoints backed by the PostgreSQL star schema."""

from datetime import date
from typing import Literal

from fastapi import APIRouter, Query

from app.api.deps import DbSession, PaginationDep
from app.schemas.analytics import (
    AnalyticsOverview,
    CustomerAnalyticsItem,
    ProductAnalyticsItem,
    RevenueAnalytics,
)
from app.schemas.common import ApiResponse, PaginatedResponse, SortOrder
from app.services.analytics_service import AnalyticsService

router = APIRouter(prefix="/analytics", tags=["Analytics"])


@router.get(
    "/overview",
    response_model=ApiResponse[AnalyticsOverview],
    summary="Get executive revenue and pipeline operational KPIs",
)
def get_analytics_overview(
    db: DbSession,
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    category: str | None = Query(default=None),
) -> ApiResponse[AnalyticsOverview]:
    data = AnalyticsService(db).get_overview(
        start_date=start_date,
        end_date=end_date,
        category=category,
    )
    return ApiResponse(message="Analytics overview retrieved", data=data)


@router.get(
    "/revenue",
    response_model=ApiResponse[RevenueAnalytics],
    summary="Get revenue trends, category breakdown, and sales channel mix",
)
def get_revenue_analytics(
    db: DbSession,
    granularity: Literal["daily", "monthly"] = Query(default="monthly"),
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    category: str | None = Query(default=None),
) -> ApiResponse[RevenueAnalytics]:
    data = AnalyticsService(db).get_revenue(
        granularity=granularity,
        start_date=start_date,
        end_date=end_date,
        category=category,
    )
    return ApiResponse(message="Revenue analytics retrieved", data=data)


@router.get(
    "/products",
    response_model=PaginatedResponse[ProductAnalyticsItem],
    summary="Get product revenue and sales performance rankings",
)
def get_product_analytics(
    db: DbSession,
    pagination: PaginationDep,
    category: str | None = Query(default=None),
    search: str | None = Query(default=None),
    sort_by: Literal["net_revenue", "units_sold", "profit_amount", "product_name"] = Query(default="net_revenue"),
    sort_order: SortOrder = Query(default="desc"),
) -> PaginatedResponse[ProductAnalyticsItem]:
    data = AnalyticsService(db).list_products(
        page=pagination.page,
        page_size=pagination.page_size,
        category=category,
        search=search,
        sort_by=sort_by,
        sort_order=sort_order,
    )
    return PaginatedResponse(message="Product analytics retrieved", data=data)


@router.get(
    "/customers",
    response_model=PaginatedResponse[CustomerAnalyticsItem],
    summary="Get customer lifetime value and order rankings",
)
def get_customer_analytics(
    db: DbSession,
    pagination: PaginationDep,
    country: str | None = Query(default=None),
    segment: str | None = Query(default=None),
    search: str | None = Query(default=None),
    sort_by: Literal["lifetime_revenue", "order_count", "full_name"] = Query(default="lifetime_revenue"),
    sort_order: SortOrder = Query(default="desc"),
) -> PaginatedResponse[CustomerAnalyticsItem]:
    data = AnalyticsService(db).list_customers(
        page=pagination.page,
        page_size=pagination.page_size,
        country=country,
        segment=segment,
        search=search,
        sort_by=sort_by,
        sort_order=sort_order,
    )
    return PaginatedResponse(message="Customer analytics retrieved", data=data)
