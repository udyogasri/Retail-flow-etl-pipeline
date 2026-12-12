"""Initial RetailFlow multi-schema warehouse and operations tables.

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-12-10
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0001_initial_schema"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

SCHEMAS = ("raw", "staging", "analytics", "operations", "dbt_staging", "dbt_marts")


def _json_type() -> sa.JSON:
    return sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql")


def _bigint_pk() -> sa.Integer | sa.BigInteger:
    return sa.BigInteger().with_variant(sa.Integer(), "sqlite")


def upgrade() -> None:
    bind = op.get_bind()
    is_pg = bind.dialect.name == "postgresql"
    if is_pg:
        for schema in SCHEMAS:
            op.execute(sa.text(f"CREATE SCHEMA IF NOT EXISTS {schema}"))

    # 1. operations schema tables
    op.create_table(
        "pipeline_config",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("name", sa.String(150), nullable=False, unique=True),
        sa.Column("pipeline_type", sa.String(50), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("source_type", sa.String(32), nullable=False),
        sa.Column("source_path_or_url", sa.String(500), nullable=True),
        sa.Column("schedule_cron", sa.String(100), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("retry_limit", sa.Integer(), nullable=False, server_default=sa.text("3")),
        sa.Column("retry_delay_seconds", sa.Integer(), nullable=False, server_default=sa.text("30")),
        sa.Column("incremental_column", sa.String(100), nullable=True),
        sa.Column("config_json", _json_type(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        schema="operations",
    )
    op.create_index("ix_pipeline_config_name", "pipeline_config", ["name"], schema="operations")
    op.create_index("ix_pipeline_config_type", "pipeline_config", ["pipeline_type"], schema="operations")

    op.create_table(
        "data_sources",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("original_filename", sa.String(255), nullable=False),
        sa.Column("stored_filename", sa.String(255), nullable=False, unique=True),
        sa.Column("file_path", sa.String(500), nullable=False),
        sa.Column("file_format", sa.String(20), nullable=False),
        sa.Column("entity_type", sa.String(50), nullable=False),
        sa.Column("file_size_bytes", _bigint_pk(), nullable=False, server_default=sa.text("0")),
        sa.Column("checksum_sha256", sa.String(64), nullable=False),
        sa.Column("row_count_detected", sa.Integer(), nullable=True),
        sa.Column("processing_status", sa.String(32), nullable=False, server_default="uploaded"),
        sa.Column("last_run_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("metadata_json", _json_type(), nullable=False),
        sa.Column("uploaded_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("processed_at", sa.DateTime(timezone=True), nullable=True),
        schema="operations",
    )
    op.create_index("ix_data_sources_checksum", "data_sources", ["checksum_sha256"], schema="operations")
    op.create_index(
        "ix_data_sources_entity_status",
        "data_sources",
        ["entity_type", "processing_status"],
        schema="operations",
    )

    op.create_table(
        "pipeline_runs",
        sa.Column("run_id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column(
            "pipeline_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("operations.pipeline_config.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "parent_run_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("operations.pipeline_runs.run_id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "source_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("operations.data_sources.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("trigger_type", sa.String(32), nullable=False, server_default="manual"),
        sa.Column("airflow_dag_run_id", sa.String(255), nullable=True),
        sa.Column("status", sa.String(32), nullable=False, server_default="pending"),
        sa.Column("start_time", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("end_time", sa.DateTime(timezone=True), nullable=True),
        sa.Column("duration_seconds", sa.Numeric(12, 3), nullable=True),
        sa.Column("records_extracted", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("records_processed", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("records_rejected", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("records_inserted", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("records_updated", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("attempt_number", sa.Integer(), nullable=False, server_default=sa.text("1")),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("error_traceback", sa.Text(), nullable=True),
        sa.Column("execution_metadata", _json_type(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        schema="operations",
    )
    op.create_index("ix_pipeline_runs_status", "pipeline_runs", ["status"], schema="operations")
    op.create_index(
        "ix_pipeline_runs_pipeline_status",
        "pipeline_runs",
        ["pipeline_id", "status"],
        schema="operations",
    )
    op.create_index("ix_pipeline_runs_start_time", "pipeline_runs", ["start_time"], schema="operations")

    op.create_table(
        "pipeline_run_logs",
        sa.Column("id", _bigint_pk(), primary_key=True, autoincrement=True),
        sa.Column(
            "run_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("operations.pipeline_runs.run_id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("task_name", sa.String(100), nullable=False),
        sa.Column("severity", sa.String(20), nullable=False, server_default="INFO"),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("stack_trace", sa.Text(), nullable=True),
        sa.Column("context", _json_type(), nullable=False),
        sa.Column("logged_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        schema="operations",
    )
    op.create_index(
        "ix_pipeline_run_logs_run_severity",
        "pipeline_run_logs",
        ["run_id", "severity"],
        schema="operations",
    )
    op.create_index("ix_pipeline_run_logs_logged_at", "pipeline_run_logs", ["logged_at"], schema="operations")

    op.create_table(
        "data_quality_results",
        sa.Column("id", _bigint_pk(), primary_key=True, autoincrement=True),
        sa.Column(
            "run_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("operations.pipeline_runs.run_id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("entity_name", sa.String(100), nullable=False),
        sa.Column("check_name", sa.String(150), nullable=False),
        sa.Column("check_type", sa.String(50), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("records_checked", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("records_failed", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("details", _json_type(), nullable=False),
        sa.Column("checked_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        schema="operations",
    )
    op.create_index(
        "ix_dq_results_run_entity",
        "data_quality_results",
        ["run_id", "entity_name"],
        schema="operations",
    )
    op.create_index("ix_dq_results_status", "data_quality_results", ["status"], schema="operations")

    op.create_table(
        "rejected_records",
        sa.Column("id", _bigint_pk(), primary_key=True, autoincrement=True),
        sa.Column(
            "run_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("operations.pipeline_runs.run_id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("raw_record_id", _bigint_pk(), nullable=True),
        sa.Column("entity_name", sa.String(100), nullable=False),
        sa.Column("source_name", sa.String(255), nullable=False),
        sa.Column("source_row_number", sa.Integer(), nullable=True),
        sa.Column("rejection_stage", sa.String(50), nullable=False),
        sa.Column("rejection_reason", sa.Text(), nullable=False),
        sa.Column("validation_errors", _json_type(), nullable=False),
        sa.Column("raw_payload", _json_type(), nullable=False),
        sa.Column("resolved", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("rejected_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        schema="operations",
    )
    op.create_index(
        "ix_rejected_records_run_entity",
        "rejected_records",
        ["run_id", "entity_name"],
        schema="operations",
    )
    op.create_index("ix_rejected_records_stage", "rejected_records", ["rejection_stage"], schema="operations")

    op.create_table(
        "etl_watermarks",
        sa.Column("id", _bigint_pk(), primary_key=True, autoincrement=True),
        sa.Column(
            "pipeline_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("operations.pipeline_config.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("entity_name", sa.String(100), nullable=False),
        sa.Column("source_name", sa.String(255), nullable=False),
        sa.Column("watermark_column", sa.String(100), nullable=False),
        sa.Column("last_watermark_value", sa.String(255), nullable=True),
        sa.Column("last_watermark_timestamp", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_processed_file_checksum", sa.String(64), nullable=True),
        sa.Column(
            "last_run_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("operations.pipeline_runs.run_id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint(
            "pipeline_id",
            "entity_name",
            "source_name",
            name="uq_etl_watermark_pipeline_entity_source",
        ),
        schema="operations",
    )

    # 2. raw schema tables
    for raw_table in ("raw_orders", "raw_customers", "raw_products"):
        op.create_table(
            raw_table,
            sa.Column("id", _bigint_pk(), primary_key=True, autoincrement=True),
            sa.Column(
                "run_id",
                sa.Uuid(as_uuid=True),
                sa.ForeignKey("operations.pipeline_runs.run_id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column(
                "source_id",
                sa.Uuid(as_uuid=True),
                sa.ForeignKey("operations.data_sources.id", ondelete="SET NULL"),
                nullable=True,
            ),
            sa.Column("source_name", sa.String(255), nullable=False),
            sa.Column("source_type", sa.String(32), nullable=False),
            sa.Column("source_row_number", sa.Integer(), nullable=True),
            sa.Column("source_record_hash", sa.String(64), nullable=False),
            sa.Column("raw_payload", _json_type(), nullable=False),
            sa.Column("record_status", sa.String(32), nullable=False, server_default="extracted"),
            sa.Column("extracted_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            schema="raw",
        )
        op.create_index(f"ix_{raw_table}_run_id", raw_table, ["run_id"], schema="raw")
        op.create_index(f"ix_{raw_table}_extracted_at", raw_table, ["extracted_at"], schema="raw")
        op.create_index(f"ix_{raw_table}_source_hash", raw_table, ["source_record_hash"], schema="raw")

    # 3. staging schema tables
    op.create_table(
        "stg_customers",
        sa.Column("id", _bigint_pk(), primary_key=True, autoincrement=True),
        sa.Column("customer_id", sa.String(64), nullable=False, unique=True),
        sa.Column("first_name", sa.String(100), nullable=True),
        sa.Column("last_name", sa.String(100), nullable=True),
        sa.Column("full_name", sa.String(200), nullable=False),
        sa.Column("email", sa.String(255), nullable=False),
        sa.Column("phone", sa.String(50), nullable=True),
        sa.Column("city", sa.String(100), nullable=True),
        sa.Column("state", sa.String(100), nullable=True),
        sa.Column("country", sa.String(100), nullable=False, server_default="Unknown"),
        sa.Column("segment", sa.String(50), nullable=True),
        sa.Column("source_updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("record_hash", sa.String(64), nullable=False),
        sa.Column(
            "last_run_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("operations.pipeline_runs.run_id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("source_name", sa.String(255), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        schema="staging",
    )
    op.create_index("ix_stg_customers_email", "stg_customers", ["email"], schema="staging")
    op.create_index(
        "ix_stg_customers_source_updated_at",
        "stg_customers",
        ["source_updated_at"],
        schema="staging",
    )

    op.create_table(
        "stg_products",
        sa.Column("id", _bigint_pk(), primary_key=True, autoincrement=True),
        sa.Column("product_id", sa.String(64), nullable=False, unique=True),
        sa.Column("product_name", sa.String(255), nullable=False),
        sa.Column("category", sa.String(100), nullable=False),
        sa.Column("subcategory", sa.String(100), nullable=True),
        sa.Column("brand", sa.String(100), nullable=True),
        sa.Column("unit_price", sa.Numeric(12, 2), nullable=False),
        sa.Column("unit_cost", sa.Numeric(12, 2), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("source_updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("record_hash", sa.String(64), nullable=False),
        sa.Column(
            "last_run_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("operations.pipeline_runs.run_id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("source_name", sa.String(255), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint("unit_price >= 0", name="ck_stg_products_unit_price_nonneg"),
        sa.CheckConstraint("unit_cost >= 0", name="ck_stg_products_unit_cost_nonneg"),
        schema="staging",
    )
    op.create_index("ix_stg_products_category", "stg_products", ["category"], schema="staging")
    op.create_index(
        "ix_stg_products_source_updated_at",
        "stg_products",
        ["source_updated_at"],
        schema="staging",
    )

    op.create_table(
        "stg_orders",
        sa.Column("id", _bigint_pk(), primary_key=True, autoincrement=True),
        sa.Column("order_line_key", sa.String(128), nullable=False, unique=True),
        sa.Column("order_id", sa.String(64), nullable=False),
        sa.Column("customer_id", sa.String(64), nullable=False),
        sa.Column("product_id", sa.String(64), nullable=False),
        sa.Column("order_timestamp", sa.DateTime(timezone=True), nullable=False),
        sa.Column("order_date", sa.Date(), nullable=False),
        sa.Column("quantity", sa.Integer(), nullable=False),
        sa.Column("unit_price", sa.Numeric(12, 2), nullable=False),
        sa.Column("discount_amount", sa.Numeric(12, 2), nullable=False, server_default=sa.text("0")),
        sa.Column("tax_amount", sa.Numeric(12, 2), nullable=False, server_default=sa.text("0")),
        sa.Column("total_amount", sa.Numeric(12, 2), nullable=False),
        sa.Column("currency", sa.String(10), nullable=False, server_default="USD"),
        sa.Column("order_status", sa.String(32), nullable=False),
        sa.Column("payment_method", sa.String(50), nullable=True),
        sa.Column("sales_channel", sa.String(50), nullable=False, server_default="web"),
        sa.Column("source_updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("record_hash", sa.String(64), nullable=False),
        sa.Column(
            "last_run_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("operations.pipeline_runs.run_id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("source_name", sa.String(255), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint("quantity > 0", name="ck_stg_orders_quantity_pos"),
        sa.CheckConstraint("unit_price >= 0", name="ck_stg_orders_unit_price_nonneg"),
        sa.CheckConstraint("discount_amount >= 0", name="ck_stg_orders_discount_nonneg"),
        sa.CheckConstraint("tax_amount >= 0", name="ck_stg_orders_tax_nonneg"),
        sa.CheckConstraint("total_amount >= 0", name="ck_stg_orders_total_nonneg"),
        schema="staging",
    )
    op.create_index("ix_stg_orders_order_id", "stg_orders", ["order_id"], schema="staging")
    op.create_index("ix_stg_orders_customer_id", "stg_orders", ["customer_id"], schema="staging")
    op.create_index("ix_stg_orders_product_id", "stg_orders", ["product_id"], schema="staging")
    op.create_index("ix_stg_orders_order_date", "stg_orders", ["order_date"], schema="staging")
    op.create_index(
        "ix_stg_orders_source_updated_at",
        "stg_orders",
        ["source_updated_at"],
        schema="staging",
    )

    # 4. analytics star schema tables
    op.create_table(
        "dim_date",
        sa.Column("date_key", sa.Integer(), primary_key=True, autoincrement=False),
        sa.Column("full_date", sa.Date(), nullable=False, unique=True),
        sa.Column("year", sa.SmallInteger(), nullable=False),
        sa.Column("quarter", sa.SmallInteger(), nullable=False),
        sa.Column("month", sa.SmallInteger(), nullable=False),
        sa.Column("month_name", sa.String(20), nullable=False),
        sa.Column("week_of_year", sa.SmallInteger(), nullable=False),
        sa.Column("day_of_month", sa.SmallInteger(), nullable=False),
        sa.Column("day_of_week", sa.SmallInteger(), nullable=False),
        sa.Column("day_name", sa.String(20), nullable=False),
        sa.Column("is_weekend", sa.Boolean(), nullable=False),
        schema="analytics",
    )
    op.create_index("ix_dim_date_full_date", "dim_date", ["full_date"], schema="analytics")
    op.create_index("ix_dim_date_year", "dim_date", ["year"], schema="analytics")
    op.create_index("ix_dim_date_month", "dim_date", ["month"], schema="analytics")

    op.create_table(
        "dim_customer",
        sa.Column("customer_key", _bigint_pk(), primary_key=True, autoincrement=True),
        sa.Column("customer_id", sa.String(64), nullable=False, unique=True),
        sa.Column("full_name", sa.String(200), nullable=False),
        sa.Column("email", sa.String(255), nullable=False),
        sa.Column("phone", sa.String(50), nullable=True),
        sa.Column("city", sa.String(100), nullable=True),
        sa.Column("state", sa.String(100), nullable=True),
        sa.Column("country", sa.String(100), nullable=False, server_default="Unknown"),
        sa.Column("segment", sa.String(50), nullable=True),
        sa.Column("first_seen_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("record_hash", sa.String(64), nullable=False),
        sa.Column(
            "last_run_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("operations.pipeline_runs.run_id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        schema="analytics",
    )
    op.create_index("ix_dim_customer_email", "dim_customer", ["email"], schema="analytics")
    op.create_index(
        "ix_dim_customer_country_segment",
        "dim_customer",
        ["country", "segment"],
        schema="analytics",
    )

    op.create_table(
        "dim_product",
        sa.Column("product_key", _bigint_pk(), primary_key=True, autoincrement=True),
        sa.Column("product_id", sa.String(64), nullable=False, unique=True),
        sa.Column("product_name", sa.String(255), nullable=False),
        sa.Column("category", sa.String(100), nullable=False),
        sa.Column("subcategory", sa.String(100), nullable=True),
        sa.Column("brand", sa.String(100), nullable=True),
        sa.Column("unit_price", sa.Numeric(12, 2), nullable=False),
        sa.Column("unit_cost", sa.Numeric(12, 2), nullable=False),
        sa.Column("margin_amount", sa.Numeric(12, 2), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("record_hash", sa.String(64), nullable=False),
        sa.Column(
            "last_run_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("operations.pipeline_runs.run_id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        schema="analytics",
    )
    op.create_index("ix_dim_product_category", "dim_product", ["category"], schema="analytics")

    op.create_table(
        "fact_sales",
        sa.Column("sales_key", _bigint_pk(), primary_key=True, autoincrement=True),
        sa.Column("order_line_key", sa.String(128), nullable=False, unique=True),
        sa.Column("order_id", sa.String(64), nullable=False),
        sa.Column(
            "date_key",
            sa.Integer(),
            sa.ForeignKey("analytics.dim_date.date_key", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "customer_key",
            _bigint_pk(),
            sa.ForeignKey("analytics.dim_customer.customer_key", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "product_key",
            _bigint_pk(),
            sa.ForeignKey("analytics.dim_product.product_key", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("order_timestamp", sa.DateTime(timezone=True), nullable=False),
        sa.Column("quantity", sa.Integer(), nullable=False),
        sa.Column("unit_price", sa.Numeric(12, 2), nullable=False),
        sa.Column("discount_amount", sa.Numeric(12, 2), nullable=False, server_default=sa.text("0")),
        sa.Column("tax_amount", sa.Numeric(12, 2), nullable=False, server_default=sa.text("0")),
        sa.Column("gross_amount", sa.Numeric(12, 2), nullable=False),
        sa.Column("net_revenue", sa.Numeric(12, 2), nullable=False),
        sa.Column("cost_amount", sa.Numeric(12, 2), nullable=False),
        sa.Column("profit_amount", sa.Numeric(12, 2), nullable=False),
        sa.Column("order_status", sa.String(32), nullable=False),
        sa.Column("sales_channel", sa.String(50), nullable=False, server_default="web"),
        sa.Column("payment_method", sa.String(50), nullable=True),
        sa.Column("source_name", sa.String(255), nullable=False),
        sa.Column("record_hash", sa.String(64), nullable=False),
        sa.Column(
            "last_run_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("operations.pipeline_runs.run_id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        schema="analytics",
    )
    op.create_index("ix_fact_sales_date_key", "fact_sales", ["date_key"], schema="analytics")
    op.create_index("ix_fact_sales_customer_key", "fact_sales", ["customer_key"], schema="analytics")
    op.create_index("ix_fact_sales_product_key", "fact_sales", ["product_key"], schema="analytics")
    op.create_index("ix_fact_sales_order_id", "fact_sales", ["order_id"], schema="analytics")
    op.create_index("ix_fact_sales_order_timestamp", "fact_sales", ["order_timestamp"], schema="analytics")
    op.create_index("ix_fact_sales_status", "fact_sales", ["order_status"], schema="analytics")


def downgrade() -> None:
    op.drop_table("fact_sales", schema="analytics")
    op.drop_table("dim_product", schema="analytics")
    op.drop_table("dim_customer", schema="analytics")
    op.drop_table("dim_date", schema="analytics")

    op.drop_table("stg_orders", schema="staging")
    op.drop_table("stg_products", schema="staging")
    op.drop_table("stg_customers", schema="staging")

    for raw_table in ("raw_products", "raw_customers", "raw_orders"):
        op.drop_table(raw_table, schema="raw")

    op.drop_table("etl_watermarks", schema="operations")
    op.drop_table("rejected_records", schema="operations")
    op.drop_table("data_quality_results", schema="operations")
    op.drop_table("pipeline_run_logs", schema="operations")
    op.drop_table("pipeline_runs", schema="operations")
    op.drop_table("data_sources", schema="operations")
    op.drop_table("pipeline_config", schema="operations")
