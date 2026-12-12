# RetailFlow Data Engineering Learning Guide

This guide connects core real-world data engineering concepts directly to the RetailFlow implementation.

## 1. ETL vs ELT
- **Problem Solved:** Should transformations happen in Python before loading, or inside the warehouse via SQL after loading raw data?
- **How RetailFlow Demonstrates Both:**
  - **ETL (`etl/`):** Python extracts CSV/JSON/REST data, transforms and validates with Pandas & Pandera (`etl/transform/`, `etl/validation/`), quarantines bad rows, and loads cleaned records into `staging.*` and `analytics.*`.
  - **ELT (`dbt/`):** Python loads untouched `raw.*` JSONB payloads first; **dbt Core** (`dbt/models/`) then runs SQL transformations inside PostgreSQL to materialize `dbt_staging` views and `dbt_marts` tables (`fct_sales`, `agg_daily_sales`, `agg_monthly_sales`).

## 2. Batch Processing
- **Why Required:** Processing files and periodic API slices in bounded batches (`iter_chunks(..., chunk_size=500)` in `etl/common/db.py`) maximizes throughput and keeps database transactions atomic.
- **When Things Fail:** Each stage rolls back cleanly on database error without leaving half-written staging/fact records.

## 3. Incremental Loading & Watermarks
- **Problem Solved:** Reprocessing an entire historical dataset every hour wastes CPU, I/O, and database locks.
- **How RetailFlow Implements It (`etl/load/watermark_manager.py`):**
  - `operations.etl_watermarks` tracks `last_watermark_timestamp` (for `updated_at` cursors) and `last_processed_file_checksum` (SHA-256).
  - `RestApiExtractor` passes `?updated_since=...` to fetch only new/updated records.
  - File pipelines skip unchanged files via checksum matching and filter modified files to rows strictly newer than `last_watermark_timestamp`.
  - Watermarks advance monotonically (`max(existing, new)`), so historical backfills never roll the cursor backwards.

## 4. Idempotency
- **Problem Solved:** Network timeouts, worker restarts, or Airflow retries can cause the same batch to run twice.
- **How RetailFlow Implements It (`etl/load/staging_loader.py`, `warehouse_loader.py`):**
  - Every entity has a deterministic uniqueness key (`customer_id`, `product_id`, `order_line_key`) and a content SHA-256 `record_hash`.
  - Upserts use `INSERT ... ON CONFLICT DO UPDATE` and skip rows whose `record_hash` hasn't changed—making reruns yield `0` duplicates and `0` redundant updates.

## 5. Data Warehousing, Star Schema, Facts & Dimensions
- **Star Schema (`analytics.*`):**
  - **Fact Table (`analytics.fact_sales`):** Stores quantitative events at order-line grain (`quantity`, `gross_amount`, `net_revenue`, `cost_amount`, `profit_amount`) linked via surrogate integer keys (`date_key`, `customer_key`, `product_key`).
  - **Dimension Tables (`dim_customer`, `dim_product`, `dim_date`):** Store descriptive attributes used for filtering and grouping (`category`, `country`, `segment`, `year`, `quarter`).

## 6. Data Quality & Quarantine
- **Implementation (`etl/validation/schemas.py`, `validator.py`):**
  - **Pandera** enforces data types, non-null constraints, regex email formats, positive quantities, and allowed statuses (`completed`, `shipped`, etc.).
  - Referential checks in `upsert_fact_sales` catch orphan `product_id` / `customer_id` references before FK violations crash the batch.
  - Bad rows go to `operations.rejected_records` with `rejection_stage`, `rejection_reason`, `raw_record_id`, and `raw_payload`, while valid rows proceed (`status = partial_success`).

## 7. Data Lineage
- **Implementation:** Every table carries `run_id` / `last_run_id` (`UUID` FK to `operations.pipeline_runs`) and `source_name` / `source_id`, allowing engineers to trace any revenue number in `fact_sales` back to the exact upload/API call and execution log.

## 8. Airflow DAGs, Retry Mechanisms & Backfills
- **Airflow DAGs (`airflow/dags/`):** Declare task dependency graphs (`[customers, products] >> [orders_csv, orders_api] >> dbt run >> dbt test`) while delegating execution to the independent `etl/` engine.
- **Retries:** Automatic exponential-backoff retries (`etl/common/retry.py`, Airflow `retries=3`) handle transient API/network failures; manual/API retries (`POST /api/runs/{id}/retry`) create linked runs (`parent_run_id`).
- **Backfills:** `backfill_start_date` / `backfill_end_date` (via CLI, API, or `airflow dags backfill`) reprocess historical date slices safely without corrupting forward watermarks.
