"""Pydantic schemas for pipeline configuration endpoints."""

import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

PipelineType = Literal["orders_csv", "orders_api", "customers_csv", "products_csv", "full_e2e"]
SourceType = Literal["csv", "json", "api", "composite"]


class PipelineCreate(BaseModel):
    """Payload to register a new ETL pipeline."""

    name: str = Field(..., min_length=2, max_length=150, pattern=r"^[a-zA-Z0-9_\-\s]+$")
    pipeline_type: PipelineType
    description: str | None = Field(default=None, max_length=2000)
    source_type: SourceType
    source_path_or_url: str | None = Field(default=None, max_length=500)
    schedule_cron: str | None = Field(default=None, max_length=100)
    is_active: bool = True
    retry_limit: int = Field(default=3, ge=0, le=10)
    retry_delay_seconds: int = Field(default=30, ge=1, le=3600)
    incremental_column: str | None = Field(default="updated_at", max_length=100)
    config_json: dict[str, Any] = Field(default_factory=dict)


class PipelineUpdate(BaseModel):
    """Payload to update an existing ETL pipeline configuration."""

    name: str | None = Field(default=None, min_length=2, max_length=150)
    pipeline_type: PipelineType | None = None
    description: str | None = Field(default=None, max_length=2000)
    source_type: SourceType | None = None
    source_path_or_url: str | None = Field(default=None, max_length=500)
    schedule_cron: str | None = Field(default=None, max_length=100)
    is_active: bool | None = None
    retry_limit: int | None = Field(default=None, ge=0, le=10)
    retry_delay_seconds: int | None = Field(default=None, ge=1, le=3600)
    incremental_column: str | None = Field(default=None, max_length=100)
    config_json: dict[str, Any] | None = None


class PipelineRead(BaseModel):
    """Serialized pipeline configuration."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    pipeline_type: str
    description: str | None
    source_type: str
    source_path_or_url: str | None
    schedule_cron: str | None
    is_active: bool
    retry_limit: int
    retry_delay_seconds: int
    incremental_column: str | None
    config_json: dict[str, Any]
    created_at: datetime
    updated_at: datetime


GraphNodeStatus = Literal["idle", "pending", "running", "success", "warning", "failed", "skipped"]
GraphStageType = Literal["extract", "raw", "transform", "validate", "load", "quarantine", "dbt"]
GraphEdgeKind = Literal["main", "dependency", "quarantine"]


class PipelineGraphLogEntry(BaseModel):
    """Structured task log snippet attached to a pipeline graph node."""

    task_name: str
    severity: str
    message: str
    logged_at: datetime


class PipelineGraphNode(BaseModel):
    """Visual DAG stage node with live execution status and row telemetry."""

    id: str
    label: str
    subtitle: str
    stage_type: GraphStageType
    entity: str
    table_or_source: str
    column: int
    row: int
    status: GraphNodeStatus
    records_in: int | None = None
    records_out: int | None = None
    records_rejected: int | None = None
    details: dict[str, Any] = Field(default_factory=dict)
    logs: list[PipelineGraphLogEntry] = Field(default_factory=list)


class PipelineGraphEdge(BaseModel):
    """Directed dependency edge connecting two pipeline DAG stages."""

    id: str
    source: str
    target: str
    kind: GraphEdgeKind = "main"
    label: str | None = None


class PipelineGraphRunOption(BaseModel):
    """Summary of an available historical execution selectable in the DAG viewer."""

    run_id: uuid.UUID
    status: str
    trigger_type: str
    start_time: datetime
    records_extracted: int
    records_processed: int
    records_rejected: int


class PipelineGraphRead(BaseModel):
    """Complete interactive DAG topology and live status overlay for a pipeline."""

    pipeline_id: uuid.UUID
    pipeline_name: str
    pipeline_type: str
    selected_run_id: uuid.UUID | None = None
    selected_run_status: str | None = None
    selected_run_start_time: datetime | None = None
    selected_run_duration_seconds: float | None = None
    available_runs: list[PipelineGraphRunOption] = Field(default_factory=list)
    nodes: list[PipelineGraphNode]
    edges: list[PipelineGraphEdge]
