"""Pydantic schemas for data sources, upload, data quality, and rejected records."""

import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict

EntityType = Literal["orders", "customers", "products"]


class DataSourceRead(BaseModel):
    """Uploaded or tracked source file metadata."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    original_filename: str
    stored_filename: str
    file_path: str
    file_format: str
    entity_type: str
    file_size_bytes: int
    checksum_sha256: str
    row_count_detected: int | None
    processing_status: str
    last_run_id: uuid.UUID | None
    metadata_json: dict[str, Any]
    uploaded_at: datetime
    processed_at: datetime | None


class RejectedRecordRead(BaseModel):
    """Quarantined record failing extraction, validation, or referential checks."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    run_id: uuid.UUID
    raw_record_id: int | None
    entity_name: str
    source_name: str
    source_row_number: int | None
    rejection_stage: str
    rejection_reason: str
    validation_errors: list[Any]
    raw_payload: dict[str, Any]
    resolved: bool
    rejected_at: datetime


class DataQualityResultRead(BaseModel):
    """Validation check summary result."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    run_id: uuid.UUID
    entity_name: str
    check_name: str
    check_type: str
    status: str
    records_checked: int
    records_failed: int
    details: dict[str, Any]
    checked_at: datetime


class DataQualityOverview(BaseModel):
    """Aggregated data quality metrics across runs."""

    total_checks: int
    passed_checks: int
    failed_checks: int
    warning_checks: int
    total_rejected_records: int
    rejection_reasons_breakdown: list[dict[str, Any]]
