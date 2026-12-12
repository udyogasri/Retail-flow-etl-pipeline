"""Idempotent database seed utility for dim_date and default pipeline configs."""

import sys
import uuid
from datetime import date, timedelta
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

ROOT_DIR = Path(__file__).resolve().parents[1]
BACKEND_DIR = ROOT_DIR / "backend"
for path in (str(ROOT_DIR), str(BACKEND_DIR)):
    if path not in sys.path:
        sys.path.insert(0, path)

from app.core.database import SessionLocal  # noqa: E402
from app.models.analytics import DimDate  # noqa: E402
from app.models.operations import PipelineConfig  # noqa: E402

DEFAULT_PIPELINES: list[dict] = [
    {
        "id": uuid.UUID("11111111-1111-1111-1111-111111111101"),
        "name": "customer_data_etl",
        "pipeline_type": "customers_csv",
        "description": "Extracts, validates, normalizes, and loads customer master CSV datasets.",
        "source_type": "csv",
        "source_path_or_url": "data/sample/customers.csv",
        "schedule_cron": "0 1 * * *",
        "is_active": True,
        "retry_limit": 3,
        "retry_delay_seconds": 30,
        "incremental_column": "updated_at",
        "config_json": {"entity": "customers", "chunk_size": 500},
    },
    {
        "id": uuid.UUID("11111111-1111-1111-1111-111111111102"),
        "name": "product_data_etl",
        "pipeline_type": "products_csv",
        "description": "Extracts, validates, and loads product catalog CSV datasets.",
        "source_type": "csv",
        "source_path_or_url": "data/sample/products.csv",
        "schedule_cron": "0 1 * * *",
        "is_active": True,
        "retry_limit": 3,
        "retry_delay_seconds": 30,
        "incremental_column": "updated_at",
        "config_json": {"entity": "products", "chunk_size": 500},
    },
    {
        "id": uuid.UUID("11111111-1111-1111-1111-111111111103"),
        "name": "daily_sales_csv_etl",
        "pipeline_type": "orders_csv",
        "description": "Extracts daily sales order CSV files into staging and analytics star schema.",
        "source_type": "csv",
        "source_path_or_url": "data/sample/orders.csv",
        "schedule_cron": "0 2 * * *",
        "is_active": True,
        "retry_limit": 3,
        "retry_delay_seconds": 60,
        "incremental_column": "updated_at",
        "config_json": {"entity": "orders", "chunk_size": 1000},
    },
    {
        "id": uuid.UUID("11111111-1111-1111-1111-111111111104"),
        "name": "external_sales_api_etl",
        "pipeline_type": "orders_api",
        "description": "Fetches paginated sales orders from the external REST API using watermarks.",
        "source_type": "api",
        "source_path_or_url": "/v1/orders",
        "schedule_cron": "0 */4 * * *",
        "is_active": True,
        "retry_limit": 3,
        "retry_delay_seconds": 45,
        "incremental_column": "updated_at",
        "config_json": {"entity": "orders", "page_size": 100},
    },
    {
        "id": uuid.UUID("11111111-1111-1111-1111-111111111105"),
        "name": "complete_e2e_etl",
        "pipeline_type": "full_e2e",
        "description": "Runs customers, products, CSV orders, and REST API orders end-to-end.",
        "source_type": "composite",
        "source_path_or_url": "data/sample",
        "schedule_cron": "0 3 * * *",
        "is_active": True,
        "retry_limit": 3,
        "retry_delay_seconds": 60,
        "incremental_column": "updated_at",
        "config_json": {"stages": ["customers", "products", "orders_csv", "orders_api"]},
    },
]


def seed_dim_date(
    db: Session,
    start_date: date = date(2020, 1, 1),
    end_date: date = date(2030, 12, 31),
) -> int:
    """Populate analytics.dim_date idempotently for the given inclusive range."""
    existing_keys = set(db.scalars(select(DimDate.date_key)).all())
    rows: list[DimDate] = []
    current = start_date
    while current <= end_date:
        key = int(current.strftime("%Y%m%d"))
        if key not in existing_keys:
            iso_week = current.isocalendar().week
            rows.append(
                DimDate(
                    date_key=key,
                    full_date=current,
                    year=current.year,
                    quarter=(current.month - 1) // 3 + 1,
                    month=current.month,
                    month_name=current.strftime("%B"),
                    week_of_year=iso_week,
                    day_of_month=current.day,
                    day_of_week=current.isoweekday(),
                    day_name=current.strftime("%A"),
                    is_weekend=current.isoweekday() >= 6,
                )
            )
        current += timedelta(days=1)

    if rows:
        db.add_all(rows)
        db.commit()
    return len(rows)


def seed_pipelines(db: Session) -> int:
    """Insert default pipeline configurations idempotently by pipeline name."""
    existing_names = set(db.scalars(select(PipelineConfig.name)).all())
    created = 0
    for item in DEFAULT_PIPELINES:
        if item["name"] not in existing_names:
            db.add(PipelineConfig(**item))
            created += 1
    if created:
        db.commit()
    return created


def run_seed(db: Session | None = None) -> dict[str, int]:
    """Run all warehouse reference and configuration seeds safely."""
    owns_session = db is None
    session = db or SessionLocal()
    try:
        dates_added = seed_dim_date(session)
        pipelines_added = seed_pipelines(session)
        return {"dates_added": dates_added, "pipelines_added": pipelines_added}
    finally:
        if owns_session:
            session.close()


if __name__ == "__main__":
    result = run_seed()
    print(f"Seed complete: {result}")
