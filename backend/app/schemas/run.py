"""Pydantic schemas for pipeline run execution records and logs."""

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class PipelineRunRead(BaseModel):
    """Serialized execution audit record."""

    model_config = ConfigDict(from_attributes=True)

    run_id: uuid.UUID
    pipeline_id: uuid.UUID
    pipeline_name: str | None = None
    parent_run_id: uuid.UUID | None
    source_id: uuid.UUID | None
    trigger_type: str
    airflow_dag_run_id: str | None
    status: str
    start_time: datetime
    end_time: datetime | None
    duration_seconds: Decimal | None
    records_extracted: int
    records_processed: int
    records_rejected: int
    records_inserted: int
    records_updated: int
    attempt_number: int
    error_message: str | None
    error_traceback: str | None
    execution_metadata: dict[str, Any]
    created_at: datetime
    updated_at: datetime


class PipelineRunTriggerRequest(BaseModel):
    """Optional parameters when manually triggering a pipeline."""

    source_id: uuid.UUID | None = None
    source_path: str | None = Field(default=None, max_length=500)
    full_refresh: bool = False
    backfill_start_date: date | None = None
    backfill_end_date: date | None = None
    trigger_type: str = Field(default="manual", max_length=32)


class PipelineRunLogRead(BaseModel):
    """Serialized task-level execution log entry."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    run_id: uuid.UUID
    task_name: str
    severity: str
    message: str
    stack_trace: str | None
    context: dict[str, Any]
    logged_at: datetime
