# RetailFlow Database ER Diagram & Schema Design

RetailFlow partitions PostgreSQL into four Alembic-managed schemas (`raw`, `staging`, `analytics`, `operations`) plus two dbt-managed ELT schemas (`dbt_staging`, `dbt_marts`).

```mermaid
erDiagram
    PIPELINE_CONFIG ||--o{ PIPELINE_RUNS : "triggers"
    PIPELINE_CONFIG ||--o{ ETL_WATERMARKS : "tracks"
    DATA_SOURCES ||--o{ PIPELINE_RUNS : "feeds"
    PIPELINE_RUNS ||--o{ PIPELINE_RUN_LOGS : "records"
    PIPELINE_RUNS ||--o{ DATA_QUALITY_RESULTS : "evaluates"
    PIPELINE_RUNS ||--o{ REJECTED_RECORDS : "quarantines"
    PIPELINE_RUNS ||--o| PIPELINE_RUNS : "retries"

    DIM_DATE ||--o{ FACT_SALES : "date_key"
    DIM_CUSTOMER ||--o{ FACT_SALES : "customer_key"
    DIM_PRODUCT ||--o{ FACT_SALES : "product_key"

    PIPELINE_CONFIG {
        uuid id PK
        varchar name UK
        varchar pipeline_type
        varchar source_type
        varchar schedule_cron
        boolean is_active
        integer retry_limit
    }
    DATA_SOURCES {
        uuid id PK
        varchar original_filename
        varchar stored_filename UK
        varchar file_format
        varchar entity_type
        varchar checksum_sha256
        varchar processing_status
    }
    PIPELINE_RUNS {
        uuid run_id PK
        uuid pipeline_id FK
        uuid parent_run_id FK
        uuid source_id FK
        varchar trigger_type
        varchar status
        timestamptz start_time
        timestamptz end_time
        numeric duration_seconds
        integer records_extracted
        integer records_processed
        integer records_rejected
        integer records_inserted
        integer records_updated
    }
    FACT_SALES {
        bigint sales_key PK
        varchar order_line_key UK
        varchar order_id
        integer date_key FK
        bigint customer_key FK
        bigint product_key FK
        integer quantity
        numeric gross_amount
        numeric net_revenue
        numeric cost_amount
        numeric profit_amount
        varchar order_status
        uuid last_run_id FK
    }
    DIM_CUSTOMER {
        bigint customer_key PK
        varchar customer_id UK
        varchar full_name
        varchar email
        varchar country
        varchar segment
        varchar record_hash
    }
    DIM_PRODUCT {
        bigint product_key PK
        varchar product_id UK
        varchar product_name
        varchar category
        numeric unit_price
        numeric unit_cost
        numeric margin_amount
        varchar record_hash
    }
    DIM_DATE {
        integer date_key PK
        date full_date UK
        smallint year
        smallint quarter
        smallint month
        varchar day_name
        boolean is_weekend
    }
```

## Schema Inventory

| Schema | Tables | Purpose |
| --- | --- | --- |
| `raw` | `raw_orders`, `raw_customers`, `raw_products` | Immutable JSONB landing zone preserving source payloads, file/API names, row numbers, and extraction timestamps. |
| `staging` | `stg_orders`, `stg_customers`, `stg_products` | Cleaned, typed, deduplicated records keyed by business IDs and SHA-256 `record_hash`. |
| `analytics` | `fact_sales`, `dim_customer`, `dim_product`, `dim_date` | Star schema supporting fast BI aggregations and surrogate-key joins. |
| `operations` | `pipeline_config`, `pipeline_runs`, `pipeline_run_logs`, `data_quality_results`, `rejected_records`, `etl_watermarks`, `data_sources` | Control plane, audit trail, error quarantine, incremental watermarks, and upload inventory. |
| `dbt_staging` | `stg_sales`, `stg_customers`, `stg_products` | dbt SQL views parsing `raw.*` JSONB payloads. |
| `dbt_marts` | `fct_sales`, `dim_customers`, `dim_products`, `agg_daily_sales`, `agg_monthly_sales` | dbt dimensional tables and daily/monthly KPI rollups. |
