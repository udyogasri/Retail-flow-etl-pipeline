# RetailFlow System Architecture

## Modular Separation of Responsibilities

RetailFlow cleanly separates 7 architectural concerns so no single layer absorbs unrelated responsibilities:

1. **Frontend (`frontend/`)**: React + TypeScript + Material UI dashboard communicating solely through typed REST calls (`retailflowApi.ts`) to FastAPI. Zero simulated statuses or fabricated counts.
2. **Backend REST API (`backend/`)**: FastAPI layered into `api/routers -> services -> repositories -> models`. Route handlers never implement ETL extraction, cleaning, or loading logic; `ExecutionService` dispatches runs to the independent `etl/` engine asynchronously.
3. **ETL Processing Engine (`etl/`)**: Framework-agnostic Python package (`extract`, `transform`, `validation`, `load`, `pipelines`) runnable via FastAPI background tasks, Airflow DAGs, or CLI (`python -m etl.pipelines.runner`).
4. **Orchestration (`airflow/`)**: 4 Airflow DAGs (`dag_customer_etl`, `dag_product_etl`, `dag_daily_sales_etl`, `dag_complete_e2e_etl`) handling cron scheduling, task dependencies, retries, backfills, and failure logging callbacks.
5. **PostgreSQL Data Warehouse (`database/`)**: Multi-schema warehouse (`raw`, `staging`, `analytics`, `operations`, `dbt_staging`, `dbt_marts`) managed via Alembic migrations (`database/migrations/`).
6. **dbt Transformation Layer (`dbt/`)**: SQL-based ELT models transforming raw JSONB payloads into `dbt_staging` views and `dbt_marts` dimensional/aggregate tables with schema + singular tests.
7. **Logging & Monitoring (`operations.*`)**: Every run generates a unique UUID `run_id` tracking extraction/process/rejection/insert/update counts, task-level logs, Pandera DQ check outcomes, quarantined records, and incremental watermarks.

```mermaid
flowchart TD
    UI["React + MUI Dashboard (Vite)"] -->|Axios REST / JSON| API["FastAPI Backend API"]
    AF["Airflow Scheduler / Webserver"] -->|Invokes Python ETL| ETL["Standalone Python ETL Engine"]
    API -->|Background ExecutionService| ETL
    API -->|Queries Star Schema & Ops| PG[("PostgreSQL 16 Warehouse")]

    FILES["CSV / JSON Sources (data/sample & data/raw)"] --> ETL
    MOCK["Simulated External Sales REST API"] -->|Paginated JSON + updated_since| ETL

    ETL -->|1. Immutable Land| RAW["raw.* (raw_orders, raw_customers, raw_products)"]
    ETL -->|2. Quarantine & Metrics| OPS["operations.* (runs, logs, DQ, rejected, watermarks)"]
    ETL -->|3. Clean & Deduplicate| STG["staging.* (stg_orders, stg_customers, stg_products)"]
    ETL -->|4. Star Schema Upsert| ANA["analytics.* (fact_sales, dim_customer, dim_product, dim_date)"]

    AF -->|5. dbt run & dbt test| DBT["dbt Core (dbt-postgres)"]
    DBT -->|Reads JSONB Sources| RAW
    DBT -->|Builds Views & Marts| MARTS["dbt_staging & dbt_marts"]
    MARTS --> PG
```
