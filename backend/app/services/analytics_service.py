"""Service layer for warehouse BI and operational dashboard analytics."""

from datetime import date
from typing import Literal

from sqlalchemy.orm import Session

from app.repositories.analytics_repo import AnalyticsRepository
from app.schemas.analytics import (
    AnalyticsOverview,
    CustomerAnalyticsItem,
    ProductAnalyticsItem,
    RevenueAnalytics,
)
from app.schemas.common import PaginatedData


class AnalyticsService:
    """Computes aggregated metrics from live star-schema and operational tables."""

    def __init__(self, db: Session) -> None:
        self.repo = AnalyticsRepository(db)

    def get_overview(
        self,
        *,
        start_date: date | None = None,
        end_date: date | None = None,
        category: str | None = None,
    ) -> AnalyticsOverview:
        return AnalyticsOverview(**self.repo.get_overview(start_date=start_date, end_date=end_date, category=category))

    def get_revenue(
        self,
        *,
        granularity: Literal["daily", "monthly"] = "monthly",
        start_date: date | None = None,
        end_date: date | None = None,
        category: str | None = None,
    ) -> RevenueAnalytics:
        return RevenueAnalytics(
            **self.repo.get_revenue(
                granularity=granularity,
                start_date=start_date,
                end_date=end_date,
                category=category,
            )
        )

    def list_products(
        self,
        *,
        page: int,
        page_size: int,
        category: str | None = None,
        search: str | None = None,
        sort_by: str = "net_revenue",
        sort_order: str = "desc",
    ) -> PaginatedData[ProductAnalyticsItem]:
        items, total = self.repo.list_top_products(
            page=page,
            page_size=page_size,
            category=category,
            search=search,
            sort_by=sort_by,
            sort_order=sort_order,
        )
        return PaginatedData.build(
            items=[ProductAnalyticsItem(**i) for i in items],
            total=total,
            page=page,
            page_size=page_size,
        )

    def list_customers(
        self,
        *,
        page: int,
        page_size: int,
        country: str | None = None,
        segment: str | None = None,
        search: str | None = None,
        sort_by: str = "lifetime_revenue",
        sort_order: str = "desc",
    ) -> PaginatedData[CustomerAnalyticsItem]:
        items, total = self.repo.list_top_customers(
            page=page,
            page_size=page_size,
            country=country,
            segment=segment,
            search=search,
            sort_by=sort_by,
            sort_order=sort_order,
        )
        return PaginatedData.build(
            items=[CustomerAnalyticsItem(**i) for i in items],
            total=total,
            page=page,
            page_size=page_size,
        )
