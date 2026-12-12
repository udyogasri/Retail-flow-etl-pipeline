"""Service layer for file uploads, data sources, rejected records, and quality metrics."""

import uuid
from pathlib import Path

from fastapi import UploadFile
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import BadRequestError
from app.models.operations import DataSource
from app.repositories.data_repo import DataRepository
from app.schemas.common import PaginatedData
from app.schemas.data import (
    DataQualityOverview,
    DataQualityResultRead,
    DataSourceRead,
    EntityType,
    RejectedRecordRead,
)
from etl.common.exceptions import ExtractionError
from etl.extract.csv_extractor import CsvExtractor
from etl.extract.json_extractor import JsonExtractor

ALLOWED_UPLOAD_EXTENSIONS = {".csv", ".json", ".ndjson"}


class DataService:
    """Manages source uploads and data quality observability queries."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.repo = DataRepository(db)
        self.settings = get_settings()

    async def upload_source_file(
        self,
        *,
        file: UploadFile,
        entity_type: EntityType,
    ) -> DataSourceRead:
        original_name = Path(file.filename or "").name
        if not original_name:
            raise BadRequestError("Uploaded file must include a valid filename.")

        ext = Path(original_name).suffix.lower()
        if ext not in ALLOWED_UPLOAD_EXTENSIONS:
            raise BadRequestError(f"Unsupported file extension '{ext}'. Allowed extensions: .csv, .json, .ndjson")

        content = await file.read()
        max_bytes = self.settings.max_upload_size_mb * 1024 * 1024
        if not content:
            raise BadRequestError("Uploaded file cannot be empty.")
        if len(content) > max_bytes:
            raise BadRequestError(f"File exceeds maximum allowed size of {self.settings.max_upload_size_mb} MB.")

        raw_dir = self.settings.data_dir / "raw"
        raw_dir.mkdir(parents=True, exist_ok=True)
        source_id = uuid.uuid4()
        stored_name = f"{source_id.hex}_{original_name}"
        dest_path = raw_dir / stored_name
        dest_path.write_bytes(content)

        # Validate structure upfront using independent ETL extractors so invalid files fail fast.
        try:
            extractor = CsvExtractor(dest_path) if ext == ".csv" else JsonExtractor(dest_path)
            batch = extractor.extract()
        except ExtractionError as exc:
            dest_path.unlink(missing_ok=True)
            raise BadRequestError(str(exc)) from exc

        file_format = "csv" if ext == ".csv" else "json"
        record = DataSource(
            id=source_id,
            original_filename=original_name,
            stored_filename=stored_name,
            file_path=str(dest_path),
            file_format=file_format,
            entity_type=entity_type,
            file_size_bytes=len(content),
            checksum_sha256=batch.file_checksum or "",
            row_count_detected=len(batch.records),
            processing_status="uploaded",
            metadata_json={
                "sample_columns": list(batch.records[0].raw_payload.keys()) if batch.records else [],
                "content_type": file.content_type,
            },
        )
        saved = self.repo.create_source(record)
        return DataSourceRead.model_validate(saved)

    def list_sources(
        self,
        *,
        page: int,
        page_size: int,
        entity_type: str | None = None,
        file_format: str | None = None,
        processing_status: str | None = None,
        search: str | None = None,
        sort_by: str = "uploaded_at",
        sort_order: str = "desc",
    ) -> PaginatedData[DataSourceRead]:
        items, total = self.repo.list_sources(
            page=page,
            page_size=page_size,
            entity_type=entity_type,
            file_format=file_format,
            processing_status=processing_status,
            search=search,
            sort_by=sort_by,
            sort_order=sort_order,
        )
        return PaginatedData.build(
            items=[DataSourceRead.model_validate(item) for item in items],
            total=total,
            page=page,
            page_size=page_size,
        )

    def list_rejected_records(
        self,
        *,
        page: int,
        page_size: int,
        run_id: uuid.UUID | None = None,
        entity_name: str | None = None,
        rejection_stage: str | None = None,
        resolved: bool | None = None,
        search: str | None = None,
        sort_by: str = "rejected_at",
        sort_order: str = "desc",
    ) -> PaginatedData[RejectedRecordRead]:
        items, total = self.repo.list_rejected_records(
            page=page,
            page_size=page_size,
            run_id=run_id,
            entity_name=entity_name,
            rejection_stage=rejection_stage,
            resolved=resolved,
            search=search,
            sort_by=sort_by,
            sort_order=sort_order,
        )
        return PaginatedData.build(
            items=[RejectedRecordRead.model_validate(item) for item in items],
            total=total,
            page=page,
            page_size=page_size,
        )

    def list_quality_results(
        self,
        *,
        page: int,
        page_size: int,
        run_id: uuid.UUID | None = None,
        entity_name: str | None = None,
        status: str | None = None,
        check_type: str | None = None,
        sort_by: str = "checked_at",
        sort_order: str = "desc",
    ) -> PaginatedData[DataQualityResultRead]:
        items, total = self.repo.list_quality_results(
            page=page,
            page_size=page_size,
            run_id=run_id,
            entity_name=entity_name,
            status=status,
            check_type=check_type,
            sort_by=sort_by,
            sort_order=sort_order,
        )
        return PaginatedData.build(
            items=[DataQualityResultRead.model_validate(item) for item in items],
            total=total,
            page=page,
            page_size=page_size,
        )

    def get_quality_overview(self) -> DataQualityOverview:
        return DataQualityOverview(**self.repo.get_quality_overview())
