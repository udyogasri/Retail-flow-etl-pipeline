"""Unit tests for Phase 1 configuration, models, and seed helpers."""

import pytest

from app.core.config import Settings
from app.models import Base
from database.seed import DEFAULT_PIPELINES, seed_dim_date, seed_pipelines


@pytest.mark.unit
def test_settings_builds_postgres_dsn_from_env() -> None:
    settings = Settings(
        _env_file=None,
        postgres_user="rf_user",
        postgres_password="rf_secret_value",
        postgres_host="db.internal",
        postgres_port=5432,
        postgres_db="retailflow_db",
        database_url=None,
    )
    assert (
        settings.sqlalchemy_database_url
        == "postgresql+psycopg2://rf_user:rf_secret_value@db.internal:5432/retailflow_db"
    )
    assert settings.cors_origin_list == ["http://localhost:5173", "http://localhost:3000"]


@pytest.mark.unit
def test_all_required_warehouse_and_ops_tables_registered() -> None:
    table_names = set(Base.metadata.tables.keys())
    expected = {
        "raw.raw_orders",
        "raw.raw_customers",
        "raw.raw_products",
        "staging.stg_orders",
        "staging.stg_customers",
        "staging.stg_products",
        "analytics.fact_sales",
        "analytics.dim_customer",
        "analytics.dim_product",
        "analytics.dim_date",
        "operations.pipeline_config",
        "operations.pipeline_runs",
        "operations.pipeline_run_logs",
        "operations.data_quality_results",
        "operations.rejected_records",
        "operations.etl_watermarks",
        "operations.data_sources",
    }
    assert expected.issubset(table_names)


@pytest.mark.unit
def test_seed_helpers_are_idempotent(db_session) -> None:
    # Fixtures already seeded 2024-2027 dates and default pipelines; second call adds 0.
    from datetime import date

    assert seed_dim_date(db_session, start_date=date(2024, 1, 1), end_date=date(2027, 12, 31)) == 0
    assert seed_pipelines(db_session) == 0
    assert len(DEFAULT_PIPELINES) == 5
