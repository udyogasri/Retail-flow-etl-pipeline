# RetailFlow ETL Execution Flow

## Stage-by-Stage Execution Lifecycle

Every execution—whether triggered manually from the UI/API (`POST /api/pipelines/{id}/run`), retried (`POST /api/runs/{id}/retry`), scheduled via Airflow, or invoked via CLI—follows the deterministic flow implemented in `etl/pipelines/runner.py`:

```mermaid
sequenceDiagram
    participant Caller as "API / Airflow / CLI"
    participant Runs as "operations.pipeline_runs"
    participant WM as "operations.etl_watermarks"
    participant Ext as "Extractors (CSV / JSON / REST)"
    participant Raw as "raw.* Tables"
    participant Trn as "Transformers & Pandera"
    participant Rej as "operations.rejected_records"
    participant Load as "staging.* & analytics.*"

    Caller->>Runs: Create run_id (status = pending -> running)
    Runs->>WM: Read last_watermark_timestamp & file checksum
    Ext->>Ext: Validate extension/format or paginate HTTP API (updated_since)
    alt Unchanged file checksum (incremental)
        Ext-->>Runs: Log incremental skip (0 records extracted)
    else New or modified data
        Ext->>Raw: Insert untouched JSONB payloads + source_record_hash
        Raw->>Trn: Normalize headers, dates, names, emails; deduplicate; run Pandera contracts
        Trn-->>Rej: Quarantine invalid rows with stage, reason, raw_record_id
        Trn->>Load: Transactional chunked ON CONFLICT upsert (stg -> dim -> fact_sales)
        Load-->>Rej: Quarantine orphan customer_id / product_id references
        Load->>WM: Advance watermark monotonically on commit
        Load->>Runs: Record extracted, processed, rejected, inserted, updated counts & duration
    end
```

## Error Handling & Retry Flow

1. **Transient Upstream Errors (`ExternalApiError`)**: `RestApiExtractor` and `PipelineRunner` retry automatically with exponential backoff up to `pipeline_config.retry_limit`.
2. **Row-Level Data Errors**: Malformed emails, unparseable dates, negative quantities/prices, Pandera schema violations, and missing `dim_customer`/`dim_product` foreign keys are quarantined in `operations.rejected_records` without aborting valid rows in the batch (`status = partial_success`).
3. **Fatal Pipeline Failures**: Missing source files, malformed JSON/CSV headers, or DB connectivity failures roll back the stage transaction, mark the run `failed` with full `error_message` and `error_traceback`, log an `ERROR` entry in `operations.pipeline_run_logs`, and preserve `parent_run_id` lineage when retried via `POST /api/runs/{id}/retry`.
