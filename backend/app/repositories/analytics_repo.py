"""Repository layer executing analytical star-schema and operational queries."""

from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from typing import Literal

from sqlalchemy import asc, desc, func, or_, select
from sqlalchemy.orm import Session

from app.models.analytics import DimCustomer, DimDate, DimProduct, FactSales
from app.models.operations import PipelineConfig, PipelineRun


def _dec(val: object) -> Decimal:
    if val is None:
        return Decimal("0.00")
    return Decimal(str(val)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


class AnalyticsRepository:
    """Read-optimized queries against analytics.* star schema and operations.* metrics."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def _base_fact_filters(
        self,
        *,
        start_date: date | None = None,
        end_date: date | None = None,
        category: str | None = None,
    ) -> list:
        filters = [FactSales.order_status != "cancelled"]
        if start_date is not None:
            filters.append(DimDate.full_date >= start_date)
        if end_date is not None:
            filters.append(DimDate.full_date <= end_date)
        if category:
            filters.append(DimProduct.category == category)
        return filters

    def get_overview(
        self,
        *,
        start_date: date | None = None,
        end_date: date | None = None,
        category: str | None = None,
    ) -> dict[str, object]:
        filters = self._base_fact_filters(start_date=start_date, end_date=end_date, category=category)
        sales_row = self.db.execute(
            select(
                func.coalesce(func.sum(FactSales.net_revenue), 0),
                func.coalesce(func.sum(FactSales.gross_amount), 0),
                func.coalesce(func.sum(FactSales.profit_amount), 0),
                func.count(func.distinct(FactSales.order_id)),
                func.count(FactSales.sales_key),
            )
            .select_from(FactSales)
            .join(DimDate, FactSales.date_key == DimDate.date_key)
            .join(DimProduct, FactSales.product_key == DimProduct.product_key)
            .where(*filters)
        ).one()

        total_rev = _dec(sales_row[0])
        gross_rev = _dec(sales_row[1])
        total_profit = _dec(sales_row[2])
        total_orders = int(sales_row[3] or 0)
        total_lines = int(sales_row[4] or 0)
        aov = (
            (total_rev / total_orders).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            if total_orders
            else Decimal("0.00")
        )

        total_customers = int(self.db.scalar(select(func.count()).select_from(DimCustomer)) or 0)
        total_products = int(self.db.scalar(select(func.count()).select_from(DimProduct)) or 0)

        total_pipelines = int(self.db.scalar(select(func.count()).select_from(PipelineConfig)) or 0)
        active_pipelines = int(
            self.db.scalar(select(func.count()).select_from(PipelineConfig).where(PipelineConfig.is_active.is_(True)))
            or 0
        )

        runs_row = self.db.execute(
            select(
                func.count(PipelineRun.run_id),
                func.coalesce(func.sum(PipelineRun.records_processed), 0),
                func.coalesce(func.sum(PipelineRun.records_rejected), 0),
                func.coalesce(func.avg(PipelineRun.duration_seconds), 0),
            )
        ).one()

        status_counts = {
            row[0]: int(row[1])
            for row in self.db.execute(
                select(PipelineRun.status, func.count(PipelineRun.run_id)).group_by(PipelineRun.status)
            ).fetchall()
        }

        return {
            "total_revenue": total_rev,
            "gross_revenue": gross_rev,
            "total_profit": total_profit,
            "total_orders": total_orders,
            "total_line_items": total_lines,
            "average_order_value": aov,
            "total_customers": total_customers,
            "total_products": total_products,
            "total_pipelines": total_pipelines,
            "active_pipelines": active_pipelines,
            "total_executions": int(runs_row[0] or 0),
            "successful_executions": status_counts.get("success", 0),
            "failed_executions": status_counts.get("failed", 0),
            "partial_success_executions": status_counts.get("partial_success", 0),
            "records_processed": int(runs_row[1] or 0),
            "records_rejected": int(runs_row[2] or 0),
            "average_execution_seconds": Decimal(str(runs_row[3] or 0)).quantize(
                Decimal("0.001"), rounding=ROUND_HALF_UP
            ),
        }

    def get_revenue(
        self,
        *,
        granularity: Literal["daily", "monthly"] = "monthly",
        start_date: date | None = None,
        end_date: date | None = None,
        category: str | None = None,
    ) -> dict[str, object]:
        filters = self._base_fact_filters(start_date=start_date, end_date=end_date, category=category)

        if granularity == "daily":
            rows = self.db.execute(
                select(
                    DimDate.full_date,
                    func.count(func.distinct(FactSales.order_id)),
                    func.coalesce(func.sum(FactSales.quantity), 0),
                    func.coalesce(func.sum(FactSales.gross_amount), 0),
                    func.coalesce(func.sum(FactSales.net_revenue), 0),
                    func.coalesce(func.sum(FactSales.profit_amount), 0),
                )
                .select_from(FactSales)
                .join(DimDate, FactSales.date_key == DimDate.date_key)
                .join(DimProduct, FactSales.product_key == DimProduct.product_key)
                .where(*filters)
                .group_by(DimDate.full_date)
                .order_by(asc(DimDate.full_date))
            ).fetchall()
            trend = []
            for d, orders, units, gross, net, profit in rows:
                net_dec = _dec(net)
                ord_int = int(orders or 0)
                trend.append(
                    {
                        "period": d.isoformat(),
                        "order_count": ord_int,
                        "units_sold": int(units or 0),
                        "gross_revenue": _dec(gross),
                        "net_revenue": net_dec,
                        "profit_amount": _dec(profit),
                        "average_order_value": (net_dec / ord_int).quantize(Decimal("0.01"))
                        if ord_int
                        else Decimal("0.00"),
                    }
                )
        else:
            rows = self.db.execute(
                select(
                    DimDate.year,
                    DimDate.month,
                    func.count(func.distinct(FactSales.order_id)),
                    func.coalesce(func.sum(FactSales.quantity), 0),
                    func.coalesce(func.sum(FactSales.gross_amount), 0),
                    func.coalesce(func.sum(FactSales.net_revenue), 0),
                    func.coalesce(func.sum(FactSales.profit_amount), 0),
                )
                .select_from(FactSales)
                .join(DimDate, FactSales.date_key == DimDate.date_key)
                .join(DimProduct, FactSales.product_key == DimProduct.product_key)
                .where(*filters)
                .group_by(DimDate.year, DimDate.month)
                .order_by(asc(DimDate.year), asc(DimDate.month))
            ).fetchall()
            trend = []
            for yr, mo, orders, units, gross, net, profit in rows:
                net_dec = _dec(net)
                ord_int = int(orders or 0)
                trend.append(
                    {
                        "period": f"{int(yr):04d}-{int(mo):02d}",
                        "order_count": ord_int,
                        "units_sold": int(units or 0),
                        "gross_revenue": _dec(gross),
                        "net_revenue": net_dec,
                        "profit_amount": _dec(profit),
                        "average_order_value": (net_dec / ord_int).quantize(Decimal("0.01"))
                        if ord_int
                        else Decimal("0.00"),
                    }
                )

        cat_rows = self.db.execute(
            select(
                DimProduct.category,
                func.count(func.distinct(FactSales.order_id)),
                func.coalesce(func.sum(FactSales.quantity), 0),
                func.coalesce(func.sum(FactSales.net_revenue), 0),
                func.coalesce(func.sum(FactSales.profit_amount), 0),
            )
            .select_from(FactSales)
            .join(DimDate, FactSales.date_key == DimDate.date_key)
            .join(DimProduct, FactSales.product_key == DimProduct.product_key)
            .where(*filters)
            .group_by(DimProduct.category)
            .order_by(desc(func.sum(FactSales.net_revenue)))
        ).fetchall()

        ch_rows = self.db.execute(
            select(
                FactSales.sales_channel,
                func.count(func.distinct(FactSales.order_id)),
                func.coalesce(func.sum(FactSales.net_revenue), 0),
            )
            .select_from(FactSales)
            .join(DimDate, FactSales.date_key == DimDate.date_key)
            .join(DimProduct, FactSales.product_key == DimProduct.product_key)
            .where(*filters)
            .group_by(FactSales.sales_channel)
            .order_by(desc(func.sum(FactSales.net_revenue)))
        ).fetchall()

        return {
            "granularity": granularity,
            "trend": trend,
            "by_category": [
                {
                    "category": r[0],
                    "order_count": int(r[1] or 0),
                    "units_sold": int(r[2] or 0),
                    "net_revenue": _dec(r[3]),
                    "profit_amount": _dec(r[4]),
                }
                for r in cat_rows
            ],
            "by_channel": [
                {
                    "sales_channel": r[0],
                    "order_count": int(r[1] or 0),
                    "net_revenue": _dec(r[2]),
                }
                for r in ch_rows
            ],
        }

    def list_top_products(
        self,
        *,
        page: int,
        page_size: int,
        category: str | None = None,
        search: str | None = None,
        sort_by: str = "net_revenue",
        sort_order: str = "desc",
    ) -> tuple[list[dict[str, object]], int]:
        units_expr = func.coalesce(func.sum(FactSales.quantity), 0)
        orders_expr = func.count(func.distinct(FactSales.order_id))
        rev_expr = func.coalesce(func.sum(FactSales.net_revenue), 0)
        profit_expr = func.coalesce(func.sum(FactSales.profit_amount), 0)

        filters = []
        if category:
            filters.append(DimProduct.category == category)
        if search:
            term = f"%{search.strip()}%"
            filters.append(or_(DimProduct.product_name.ilike(term), DimProduct.product_id.ilike(term)))

        count_stmt = select(func.count()).select_from(DimProduct)
        if filters:
            count_stmt = count_stmt.where(*filters)
        total = int(self.db.scalar(count_stmt) or 0)

        sort_map = {
            "net_revenue": rev_expr,
            "units_sold": units_expr,
            "profit_amount": profit_expr,
            "product_name": DimProduct.product_name,
        }
        sort_col = sort_map.get(sort_by, rev_expr)
        order_fn = asc if sort_order == "asc" else desc

        stmt = (
            select(
                DimProduct.product_key,
                DimProduct.product_id,
                DimProduct.product_name,
                DimProduct.category,
                DimProduct.brand,
                DimProduct.unit_price,
                DimProduct.unit_cost,
                units_expr.label("units_sold"),
                orders_expr.label("order_count"),
                rev_expr.label("net_revenue"),
                profit_expr.label("profit_amount"),
            )
            .select_from(DimProduct)
            .outerjoin(
                FactSales,
                (FactSales.product_key == DimProduct.product_key) & (FactSales.order_status != "cancelled"),
            )
        )
        if filters:
            stmt = stmt.where(*filters)
        rows = self.db.execute(
            stmt.group_by(
                DimProduct.product_key,
                DimProduct.product_id,
                DimProduct.product_name,
                DimProduct.category,
                DimProduct.brand,
                DimProduct.unit_price,
                DimProduct.unit_cost,
            )
            .order_by(order_fn(sort_col))
            .offset((page - 1) * page_size)
            .limit(page_size)
        ).fetchall()

        items = [
            {
                "product_key": int(r[0]),
                "product_id": r[1],
                "product_name": r[2],
                "category": r[3],
                "brand": r[4],
                "unit_price": _dec(r[5]),
                "unit_cost": _dec(r[6]),
                "units_sold": int(r[7] or 0),
                "order_count": int(r[8] or 0),
                "net_revenue": _dec(r[9]),
                "profit_amount": _dec(r[10]),
            }
            for r in rows
        ]
        return items, total

    def list_top_customers(
        self,
        *,
        page: int,
        page_size: int,
        country: str | None = None,
        segment: str | None = None,
        search: str | None = None,
        sort_by: str = "lifetime_revenue",
        sort_order: str = "desc",
    ) -> tuple[list[dict[str, object]], int]:
        orders_expr = func.count(func.distinct(FactSales.order_id))
        units_expr = func.coalesce(func.sum(FactSales.quantity), 0)
        rev_expr = func.coalesce(func.sum(FactSales.net_revenue), 0)
        last_dt_expr = func.max(DimDate.full_date)

        filters = []
        if country:
            filters.append(DimCustomer.country == country)
        if segment:
            filters.append(DimCustomer.segment == segment)
        if search:
            term = f"%{search.strip()}%"
            filters.append(
                or_(
                    DimCustomer.full_name.ilike(term),
                    DimCustomer.email.ilike(term),
                    DimCustomer.customer_id.ilike(term),
                )
            )

        count_stmt = select(func.count()).select_from(DimCustomer)
        if filters:
            count_stmt = count_stmt.where(*filters)
        total = int(self.db.scalar(count_stmt) or 0)

        sort_map = {
            "lifetime_revenue": rev_expr,
            "order_count": orders_expr,
            "full_name": DimCustomer.full_name,
        }
        sort_col = sort_map.get(sort_by, rev_expr)
        order_fn = asc if sort_order == "asc" else desc

        stmt = (
            select(
                DimCustomer.customer_key,
                DimCustomer.customer_id,
                DimCustomer.full_name,
                DimCustomer.email,
                DimCustomer.country,
                DimCustomer.segment,
                orders_expr.label("order_count"),
                units_expr.label("units_purchased"),
                rev_expr.label("lifetime_revenue"),
                last_dt_expr.label("last_order_date"),
            )
            .select_from(DimCustomer)
            .outerjoin(
                FactSales,
                (FactSales.customer_key == DimCustomer.customer_key) & (FactSales.order_status != "cancelled"),
            )
            .outerjoin(DimDate, FactSales.date_key == DimDate.date_key)
        )
        if filters:
            stmt = stmt.where(*filters)
        rows = self.db.execute(
            stmt.group_by(
                DimCustomer.customer_key,
                DimCustomer.customer_id,
                DimCustomer.full_name,
                DimCustomer.email,
                DimCustomer.country,
                DimCustomer.segment,
            )
            .order_by(order_fn(sort_col))
            .offset((page - 1) * page_size)
            .limit(page_size)
        ).fetchall()

        items = []
        for r in rows:
            ord_cnt = int(r[6] or 0)
            lt_rev = _dec(r[8])
            items.append(
                {
                    "customer_key": int(r[0]),
                    "customer_id": r[1],
                    "full_name": r[2],
                    "email": r[3],
                    "country": r[4],
                    "segment": r[5],
                    "order_count": ord_cnt,
                    "units_purchased": int(r[7] or 0),
                    "lifetime_revenue": lt_rev,
                    "average_order_value": (lt_rev / ord_cnt).quantize(Decimal("0.01")) if ord_cnt else Decimal("0.00"),
                    "last_order_date": r[9],
                }
            )
        return items, total
