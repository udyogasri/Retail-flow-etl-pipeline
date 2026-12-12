"""Shared Airflow task wrappers delegating execution to the independent etl package."""

import logging
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any

from retailflow_callbacks import (
    on_task_failure_callback,
    on_task_retry_callback,
)

from etl.common.config import get_etl_settings
from etl.pipelines.runner import PipelineRunner

logger = logging.getLogger("retailflow.airflow")

DEFAULT_DAG_ARGS: dict[str, Any] = {
    "owner": "retailflow-data-engineering",
    "depends_on_past": False,
    "email_on_failure": False,
    "email_on_retry": False,
    "retries": 3,
    "retry_delay": timedelta(minutes=2),
    "retry_exponential_backoff": True,
    "max_retry_delay": timedelta(minutes=15),
    "on_failure_callback": on_task_failure_callback,
    "on_retry_callback": on_task_retry_callback,
}

DAG_START_DATE = datetime(2026, 1, 1, tzinfo=UTC)


def verify_source_file_task(relative_or_abs_path: str, **context: Any) -> str:
    """Preflight task verifying a configured CSV/JSON source file exists."""
    dag_run = context.get("dag_run")
    conf = (getattr(dag_run, "conf", None) or {}) if dag_run else {}
    target = conf.get("source_path") or relative_or_abs_path
    path = Path(target)
    if not path.is_absolute():
        candidate = Path(get_etl_settings().data_dir).parent / path
        if candidate.exists():
            path = candidate
    if not path.exists():
        raise FileNotFoundError(f"Expected ETL source file does not exist: {path}")
    logger.info("Verified source file ready: %s (%d bytes)", path, path.stat().st_size)
    return str(path)


def execute_retailflow_pipeline(
    pipeline_name: str,
    *,
    runner: PipelineRunner | None = None,
    **context: Any,
) -> dict[str, Any]:
    """Invoke the standalone Python ETL runner using Airflow run/backfill context."""
    dag_run = context.get("dag_run")
    dag_run_id = getattr(dag_run, "run_id", None)
    run_type = str(getattr(dag_run, "run_type", "scheduled"))
    conf = (getattr(dag_run, "conf", None) or {}) if dag_run else {}
    params = context.get("params") or {}

    full_refresh = bool(conf.get("full_refresh", params.get("full_refresh", False)))
    source_path = conf.get("source_path") or params.get("source_path")

    backfill_start: date | None = None
    backfill_end: date | None = None
    if conf.get("backfill_start_date"):
        backfill_start = date.fromisoformat(str(conf["backfill_start_date"]))
    if conf.get("backfill_end_date"):
        backfill_end = date.fromisoformat(str(conf["backfill_end_date"]))

    # Automatically apply Airflow backfill window when triggered via `airflow dags backfill`
    if run_type == "backfill" and backfill_start is None and context.get("data_interval_start"):
        backfill_start = context["data_interval_start"].date()
        end_dt = context.get("data_interval_end")
        if end_dt is not None:
            backfill_end = end_dt.date()

    trigger_tag = "backfill" if (run_type == "backfill" or backfill_start) else "airflow"
    active_runner = runner or PipelineRunner()
    summary = active_runner.run_pipeline(
        pipeline_name,
        trigger_type=trigger_tag,
        source_path_override=source_path,
        full_refresh=full_refresh,
        backfill_start_date=backfill_start,
        backfill_end_date=backfill_end,
        airflow_dag_run_id=str(dag_run_id) if dag_run_id else None,
    )
    logger.info(
        "Completed pipeline '%s' via Airflow run_id=%s status=%s extracted=%d processed=%d rejected=%d",
        pipeline_name,
        summary.run_id,
        summary.status,
        summary.records_extracted,
        summary.records_processed,
        summary.records_rejected,
    )
    return {
        "run_id": str(summary.run_id),
        "status": summary.status,
        "records_extracted": summary.records_extracted,
        "records_processed": summary.records_processed,
        "records_rejected": summary.records_rejected,
        "records_inserted": summary.records_inserted,
        "records_updated": summary.records_updated,
    }


def log_execution_summary(pipeline_label: str, **context: Any) -> dict[str, Any]:
    """Summarize upstream XCom execution metrics for Airflow observability."""
    ti = context.get("task_instance")
    logger.info("Airflow execution summary complete for %s (task=%s)", pipeline_label, getattr(ti, "task_id", ""))
    return {"pipeline": pipeline_label, "status": "completed"}
