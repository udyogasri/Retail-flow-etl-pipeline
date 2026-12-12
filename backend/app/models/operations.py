"""ORM models for the 'operations' schema (control plane, logs, DQ, watermarks)."""

import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, BigIntCol, BigIntPK, JSONBType, TimestampMixin


class PipelineConfig(Base, TimestampMixin):
    """Pipeline configuration registry."""

    __tablename__ = "pipeline_config"
    __table_args__ = {"schema": "operations"}

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(150), unique=True, nullable=False, index=True)
    pipeline_type: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    source_type: Mapped[str] = mapped_column(String(32), nullable=False)
    source_path_or_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    schedule_cron: Mapped[str | None] = mapped_column(String(100), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    retry_limit: Mapped[int] = mapped_column(Integer, default=3, nullable=False)
    retry_delay_seconds: Mapped[int] = mapped_column(Integer, default=30, nullable=False)
    incremental_column: Mapped[str | None] = mapped_column(String(100), nullable=True)
    config_json: Mapped[dict] = mapped_column(JSONBType, default=dict, nullable=False)

    runs: Mapped[list["PipelineRun"]] = relationship(back_populates="pipeline")
    watermarks: Mapped[list["EtlWatermark"]] = relationship(back_populates="pipeline")


class DataSource(Base):
    """Uploaded or registered external source files and metadata."""

    __tablename__ = "data_sources"
    __table_args__ = (
        Index("ix_data_sources_entity_status", "entity_type", "processing_status"),
        {"schema": "operations"},
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    stored_filename: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    file_path: Mapped[str] = mapped_column(String(500), nullable=False)
    file_format: Mapped[str] = mapped_column(String(20), nullable=False)
    entity_type: Mapped[str] = mapped_column(String(50), nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(BigIntCol, default=0, nullable=False)
    checksum_sha256: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    row_count_detected: Mapped[int | None] = mapped_column(Integer, nullable=True)
    processing_status: Mapped[str] = mapped_column(String(32), default="uploaded", nullable=False)
    last_run_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True, index=True)
    metadata_json: Mapped[dict] = mapped_column(JSONBType, default=dict, nullable=False)
    uploaded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    processed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class PipelineRun(Base, TimestampMixin):
    """Execution audit ledger for every ETL pipeline run."""

    __tablename__ = "pipeline_runs"
    __table_args__ = (
        Index("ix_pipeline_runs_pipeline_status", "pipeline_id", "status"),
        Index("ix_pipeline_runs_start_time", "start_time"),
        {"schema": "operations"},
    )

    run_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    pipeline_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("operations.pipeline_config.id", ondelete="RESTRICT"),
        nullable=False,
    )
    parent_run_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("operations.pipeline_runs.run_id", ondelete="SET NULL"),
        nullable=True,
    )
    source_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("operations.data_sources.id", ondelete="SET NULL"),
        nullable=True,
    )
    trigger_type: Mapped[str] = mapped_column(String(32), nullable=False, default="manual")
    airflow_dag_run_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="pending", index=True)
    start_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    end_time: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    duration_seconds: Mapped[Decimal | None] = mapped_column(Numeric(12, 3), nullable=True)
    records_extracted: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    records_processed: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    records_rejected: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    records_inserted: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    records_updated: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    attempt_number: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    error_traceback: Mapped[str | None] = mapped_column(Text, nullable=True)
    execution_metadata: Mapped[dict] = mapped_column(JSONBType, default=dict, nullable=False)

    pipeline: Mapped["PipelineConfig"] = relationship(back_populates="runs")
    logs: Mapped[list["PipelineRunLog"]] = relationship(back_populates="run")
    quality_results: Mapped[list["DataQualityResult"]] = relationship(back_populates="run")
    rejected_records: Mapped[list["RejectedRecord"]] = relationship(back_populates="run")


class PipelineRunLog(Base):
    """Structured task-level execution logs."""

    __tablename__ = "pipeline_run_logs"
    __table_args__ = (
        Index("ix_pipeline_run_logs_run_severity", "run_id", "severity"),
        Index("ix_pipeline_run_logs_logged_at", "logged_at"),
        {"schema": "operations"},
    )

    id: Mapped[BigIntPK]
    run_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("operations.pipeline_runs.run_id", ondelete="CASCADE"),
        nullable=False,
    )
    task_name: Mapped[str] = mapped_column(String(100), nullable=False)
    severity: Mapped[str] = mapped_column(String(20), nullable=False, default="INFO")
    message: Mapped[str] = mapped_column(Text, nullable=False)
    stack_trace: Mapped[str | None] = mapped_column(Text, nullable=True)
    context: Mapped[dict] = mapped_column(JSONBType, default=dict, nullable=False)
    logged_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    run: Mapped["PipelineRun"] = relationship(back_populates="logs")


class DataQualityResult(Base):
    """Validation check summary metrics per run and entity."""

    __tablename__ = "data_quality_results"
    __table_args__ = (
        Index("ix_dq_results_run_entity", "run_id", "entity_name"),
        Index("ix_dq_results_status", "status"),
        {"schema": "operations"},
    )

    id: Mapped[BigIntPK]
    run_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("operations.pipeline_runs.run_id", ondelete="CASCADE"),
        nullable=False,
    )
    entity_name: Mapped[str] = mapped_column(String(100), nullable=False)
    check_name: Mapped[str] = mapped_column(String(150), nullable=False)
    check_type: Mapped[str] = mapped_column(String(50), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False)
    records_checked: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    records_failed: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    details: Mapped[dict] = mapped_column(JSONBType, default=dict, nullable=False)
    checked_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    run: Mapped["PipelineRun"] = relationship(back_populates="quality_results")


class RejectedRecord(Base):
    """Quarantined records failing extraction, schema, business, or FK checks."""

    __tablename__ = "rejected_records"
    __table_args__ = (
        Index("ix_rejected_records_run_entity", "run_id", "entity_name"),
        Index("ix_rejected_records_stage", "rejection_stage"),
        {"schema": "operations"},
    )

    id: Mapped[BigIntPK]
    run_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("operations.pipeline_runs.run_id", ondelete="CASCADE"),
        nullable=False,
    )
    raw_record_id: Mapped[int | None] = mapped_column(BigIntCol, nullable=True)
    entity_name: Mapped[str] = mapped_column(String(100), nullable=False)
    source_name: Mapped[str] = mapped_column(String(255), nullable=False)
    source_row_number: Mapped[int | None] = mapped_column(Integer, nullable=True)
    rejection_stage: Mapped[str] = mapped_column(String(50), nullable=False)
    rejection_reason: Mapped[str] = mapped_column(Text, nullable=False)
    validation_errors: Mapped[list] = mapped_column(JSONBType, default=list, nullable=False)
    raw_payload: Mapped[dict] = mapped_column(JSONBType, nullable=False)
    resolved: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    rejected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    run: Mapped["PipelineRun"] = relationship(back_populates="rejected_records")


class EtlWatermark(Base):
    """Incremental extraction and load watermarks."""

    __tablename__ = "etl_watermarks"
    __table_args__ = (
        UniqueConstraint(
            "pipeline_id",
            "entity_name",
            "source_name",
            name="uq_etl_watermark_pipeline_entity_source",
        ),
        {"schema": "operations"},
    )

    id: Mapped[BigIntPK]
    pipeline_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("operations.pipeline_config.id", ondelete="CASCADE"),
        nullable=False,
    )
    entity_name: Mapped[str] = mapped_column(String(100), nullable=False)
    source_name: Mapped[str] = mapped_column(String(255), nullable=False)
    watermark_column: Mapped[str] = mapped_column(String(100), nullable=False)
    last_watermark_value: Mapped[str | None] = mapped_column(String(255), nullable=True)
    last_watermark_timestamp: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_processed_file_checksum: Mapped[str | None] = mapped_column(String(64), nullable=True)
    last_run_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("operations.pipeline_runs.run_id", ondelete="SET NULL"),
        nullable=True,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )

    pipeline: Mapped["PipelineConfig"] = relationship(back_populates="watermarks")
