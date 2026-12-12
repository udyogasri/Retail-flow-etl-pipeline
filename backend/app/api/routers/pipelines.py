"""Pipeline configuration API routes."""

import uuid
from typing import Literal

from fastapi import APIRouter, BackgroundTasks, Query, status

from app.api.deps import DbSession, PaginationDep
from app.schemas.common import ApiResponse, PaginatedResponse, SortOrder
from app.schemas.pipeline import (
    PipelineCreate,
    PipelineGraphRead,
    PipelineRead,
    PipelineType,
    PipelineUpdate,
    SourceType,
)
from app.schemas.run import PipelineRunRead, PipelineRunTriggerRequest
from app.services.execution_service import ExecutionService
from app.services.graph_service import PipelineGraphService
from app.services.pipeline_service import PipelineService
from app.services.run_service import RunService

router = APIRouter(prefix="/pipelines", tags=["Pipelines"])


@router.get(
    "",
    response_model=PaginatedResponse[PipelineRead],
    summary="List configured ETL pipelines",
)
def list_pipelines(
    db: DbSession,
    pagination: PaginationDep,
    search: str | None = Query(default=None, description="Search by name or description"),
    pipeline_type: PipelineType | None = Query(default=None),
    source_type: SourceType | None = Query(default=None),
    is_active: bool | None = Query(default=None),
    sort_by: Literal["name", "pipeline_type", "source_type", "created_at", "updated_at", "is_active"] = Query(
        default="created_at"
    ),
    sort_order: SortOrder = Query(default="desc"),
) -> PaginatedResponse[PipelineRead]:
    data = PipelineService(db).list_pipelines(
        page=pagination.page,
        page_size=pagination.page_size,
        search=search,
        pipeline_type=pipeline_type,
        source_type=source_type,
        is_active=is_active,
        sort_by=sort_by,
        sort_order=sort_order,
    )
    return PaginatedResponse(message="Pipelines retrieved", data=data)


@router.post(
    "",
    response_model=ApiResponse[PipelineRead],
    status_code=status.HTTP_201_CREATED,
    summary="Create a new pipeline configuration",
)
def create_pipeline(payload: PipelineCreate, db: DbSession) -> ApiResponse[PipelineRead]:
    created = PipelineService(db).create_pipeline(payload)
    return ApiResponse(message="Pipeline created", data=created)


@router.get(
    "/{pipeline_id}",
    response_model=ApiResponse[PipelineRead],
    summary="Get pipeline configuration by ID",
)
def get_pipeline(pipeline_id: uuid.UUID, db: DbSession) -> ApiResponse[PipelineRead]:
    pipeline = PipelineService(db).get_pipeline(pipeline_id)
    return ApiResponse(message="Pipeline retrieved", data=PipelineRead.model_validate(pipeline))


@router.put(
    "/{pipeline_id}",
    response_model=ApiResponse[PipelineRead],
    summary="Update pipeline configuration",
)
def update_pipeline(
    pipeline_id: uuid.UUID,
    payload: PipelineUpdate,
    db: DbSession,
) -> ApiResponse[PipelineRead]:
    updated = PipelineService(db).update_pipeline(pipeline_id, payload)
    return ApiResponse(message="Pipeline updated", data=updated)


@router.post(
    "/{pipeline_id}/run",
    response_model=ApiResponse[PipelineRunRead],
    status_code=status.HTTP_202_ACCEPTED,
    summary="Trigger an ETL pipeline execution",
)
def trigger_pipeline_run(
    pipeline_id: uuid.UUID,
    db: DbSession,
    background_tasks: BackgroundTasks,
    payload: PipelineRunTriggerRequest | None = None,
) -> ApiResponse[PipelineRunRead]:
    req = payload or PipelineRunTriggerRequest()
    run = ExecutionService(db).trigger_pipeline(
        pipeline_id=pipeline_id,
        request=req,
        background_tasks=background_tasks,
    )
    return ApiResponse(message="Pipeline execution triggered", data=run)


@router.get(
    "/{pipeline_id}/runs",
    response_model=PaginatedResponse[PipelineRunRead],
    summary="List execution runs for a pipeline",
)
def list_pipeline_runs(
    pipeline_id: uuid.UUID,
    db: DbSession,
    pagination: PaginationDep,
    status_filter: str | None = Query(default=None, alias="status"),
    trigger_type: str | None = Query(default=None),
    sort_by: Literal[
        "start_time",
        "end_time",
        "status",
        "duration_seconds",
        "records_extracted",
        "records_processed",
        "records_rejected",
    ] = Query(default="start_time"),
    sort_order: SortOrder = Query(default="desc"),
) -> PaginatedResponse[PipelineRunRead]:
    data = RunService(db).list_runs(
        page=pagination.page,
        page_size=pagination.page_size,
        pipeline_id=pipeline_id,
        status=status_filter,
        trigger_type=trigger_type,
        sort_by=sort_by,
        sort_order=sort_order,
    )
    return PaginatedResponse(message="Pipeline runs retrieved", data=data)


@router.get(
    "/{pipeline_id}/graph",
    response_model=ApiResponse[PipelineGraphRead],
    summary="Get DAG topology and live stage execution status for a pipeline",
)
def get_pipeline_graph(
    pipeline_id: uuid.UUID,
    db: DbSession,
    run_id: uuid.UUID | None = Query(default=None, description="Optional run UUID to overlay"),
) -> ApiResponse[PipelineGraphRead]:
    graph = PipelineGraphService(db).get_pipeline_graph(pipeline_id=pipeline_id, run_id=run_id)
    return ApiResponse(message="Pipeline graph retrieved", data=graph)
