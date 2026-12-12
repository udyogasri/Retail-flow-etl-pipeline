"""Airflow task failure and retry notification callbacks for RetailFlow."""

import logging
from typing import Any

logger = logging.getLogger("retailflow.airflow.callbacks")


def on_task_failure_callback(context: dict[str, Any]) -> None:
    """Emit structured failure notification logs when an Airflow task fails."""
    ti = context.get("task_instance")
    dag_run = context.get("dag_run")
    exc = context.get("exception")
    logger.error(
        "AIRFLOW_TASK_FAILURE dag_id=%s task_id=%s run_id=%s logical_date=%s try_number=%s error=%s",
        getattr(ti, "dag_id", "unknown"),
        getattr(ti, "task_id", "unknown"),
        getattr(dag_run, "run_id", "unknown"),
        context.get("logical_date"),
        getattr(ti, "try_number", None),
        exc,
    )


def on_task_retry_callback(context: dict[str, Any]) -> None:
    """Emit structured retry warning logs when an Airflow task retries."""
    ti = context.get("task_instance")
    dag_run = context.get("dag_run")
    exc = context.get("exception")
    logger.warning(
        "AIRFLOW_TASK_RETRY dag_id=%s task_id=%s run_id=%s try_number=%s reason=%s",
        getattr(ti, "dag_id", "unknown"),
        getattr(ti, "task_id", "unknown"),
        getattr(dag_run, "run_id", "unknown"),
        getattr(ti, "try_number", None),
        exc,
    )
