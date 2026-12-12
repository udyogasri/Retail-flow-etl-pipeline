"""Data upload, source inventory, rejected records, and quality check API routes."""

import uuid
from typing import Literal

from fastapi import APIRouter, File, Form, Query, UploadFile, status

from app.api.deps import DbSession, PaginationDep
from app.schemas.common import ApiResponse, PaginatedResponse, SortOrder
from app.schemas.data import (
    DataQualityOverview,
    DataQualityResultRead,
    DataSourceRead,
    EntityType,
    RejectedRecordRead,
)
from app.services.data_service import DataService

router = APIRouter(prefix="/data", tags=["Data & Quality"])


@router.post(
    "/upload",
    response_model=ApiResponse[DataSourceRead],
    status_code=status.HTTP_201_CREATED,
    summary="Upload a CSV or JSON data source file",
)
async def upload_data_file(
    db: DbSession,
    file: UploadFile = File(..., description="CSV or JSON source file"),
    entity_type: EntityType = Form(..., description="Target entity: orders, customers, or products"),
) -> ApiResponse[DataSourceRead]:
    created = await DataService(db).upload_source_file(file=file, entity_type=entity_type)
    return ApiResponse(message="Data source uploaded and validated", data=created)


@router.get(
    "/sources",
    response_model=PaginatedResponse[DataSourceRead],
    summary="List uploaded data sources and processing status",
)
def list_data_sources(
    db: DbSession,
    pagination: PaginationDep,
    entity_type: EntityType | None = Query(default=None),
    file_format: Literal["csv", "json", "api"] | None = Query(default=None),
    processing_status: Literal["uploaded", "processing", "processed", "failed"] | None = Query(default=None),
    search: str | None = Query(default=None),
    sort_by: Literal["uploaded_at", "original_filename", "file_size_bytes", "processing_status"] = Query(
        default="uploaded_at"
    ),
    sort_order: SortOrder = Query(default="desc"),
) -> PaginatedResponse[DataSourceRead]:
    data = DataService(db).list_sources(
        page=pagination.page,
        page_size=pagination.page_size,
        entity_type=entity_type,
        file_format=file_format,
        processing_status=processing_status,
        search=search,
        sort_by=sort_by,
        sort_order=sort_order,
    )
    return PaginatedResponse(message="Data sources retrieved", data=data)


@router.get(
    "/rejected-records",
    response_model=PaginatedResponse[RejectedRecordRead],
    summary="List quarantined records with rejection reasons",
)
def list_rejected_records(
    db: DbSession,
    pagination: PaginationDep,
    run_id: uuid.UUID | None = Query(default=None),
    entity_name: EntityType | None = Query(default=None),
    rejection_stage: str | None = Query(default=None),
    resolved: bool | None = Query(default=None),
    search: str | None = Query(default=None),
    sort_by: Literal["rejected_at", "entity_name", "rejection_stage"] = Query(default="rejected_at"),
    sort_order: SortOrder = Query(default="desc"),
) -> PaginatedResponse[RejectedRecordRead]:
    data = DataService(db).list_rejected_records(
        page=pagination.page,
        page_size=pagination.page_size,
        run_id=run_id,
        entity_name=entity_name,
        rejection_stage=rejection_stage,
        resolved=resolved,
        search=search,
        sort_by=sort_by,
        sort_order=sort_order,
    )
    return PaginatedResponse(message="Rejected records retrieved", data=data)


@router.get(
    "/quality-results",
    response_model=PaginatedResponse[DataQualityResultRead],
    summary="List data quality validation check results",
)
def list_quality_results(
    db: DbSession,
    pagination: PaginationDep,
    run_id: uuid.UUID | None = Query(default=None),
    entity_name: EntityType | None = Query(default=None),
    status_filter: Literal["passed", "failed", "warning"] | None = Query(default=None, alias="status"),
    check_type: str | None = Query(default=None),
    sort_by: Literal["checked_at", "entity_name", "status", "records_failed"] = Query(default="checked_at"),
    sort_order: SortOrder = Query(default="desc"),
) -> PaginatedResponse[DataQualityResultRead]:
    data = DataService(db).list_quality_results(
        page=pagination.page,
        page_size=pagination.page_size,
        run_id=run_id,
        entity_name=entity_name,
        status=status_filter,
        check_type=check_type,
        sort_by=sort_by,
        sort_order=sort_order,
    )
    return PaginatedResponse(message="Data quality results retrieved", data=data)


@router.get(
    "/quality-summary",
    response_model=ApiResponse[DataQualityOverview],
    summary="Get aggregated data quality pass/fail metrics",
)
def get_quality_summary(db: DbSession) -> ApiResponse[DataQualityOverview]:
    return ApiResponse(
        message="Data quality summary retrieved",
        data=DataService(db).get_quality_overview(),
    )
