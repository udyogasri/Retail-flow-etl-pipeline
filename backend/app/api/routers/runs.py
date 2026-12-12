"""Pipeline execution audit API routes."""

import uuid
from typing import Literal

from fastapi import APIRouter, BackgroundTasks, Query, status

from app.api.deps import DbSession, PaginationDep
from app.schemas.common import ApiResponse, PaginatedResponse, SortOrder
from app.schemas.run import PipelineRunLogRead, PipelineRunRead
from app.services.execution_service import ExecutionService
from app.services.run_service import RunService

router = APIRouter(prefix="/runs", tags=["Executions"])


@router.get(
    "",
    response_model=PaginatedResponse[PipelineRunRead],
    summary="List all pipeline executions",
)
def list_runs(
    db: DbSession,
    pagination: PaginationDep,
    pipeline_id: uuid.UUID | None = Query(default=None),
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
    return PaginatedResponse(message="Runs retrieved", data=data)


@router.get(
    "/{run_id}",
    response_model=ApiResponse[PipelineRunRead],
    summary="Get execution details by run ID",
)
def get_run(run_id: uuid.UUID, db: DbSession) -> ApiResponse[PipelineRunRead]:
    run = RunService(db).get_run(run_id)
    return ApiResponse(message="Run retrieved", data=run)


@router.post(
    "/{run_id}/retry",
    response_model=ApiResponse[PipelineRunRead],
    status_code=status.HTTP_202_ACCEPTED,
    summary="Retry a failed or completed pipeline execution",
)
def retry_run(
    run_id: uuid.UUID,
    db: DbSession,
    background_tasks: BackgroundTasks,
) -> ApiResponse[PipelineRunRead]:
    retried = ExecutionService(db).retry_run(run_id=run_id, background_tasks=background_tasks)
    return ApiResponse(message="Pipeline retry triggered", data=retried)


@router.get(
    "/{run_id}/logs",
    response_model=PaginatedResponse[PipelineRunLogRead],
    summary="List task logs for a specific pipeline execution",
)
def get_run_logs(
    run_id: uuid.UUID,
    db: DbSession,
    pagination: PaginationDep,
    severity: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] | None = Query(default=None),
    task_name: str | None = Query(default=None),
    search: str | None = Query(default=None),
    sort_order: SortOrder = Query(default="asc"),
) -> PaginatedResponse[PipelineRunLogRead]:
    data = RunService(db).list_logs(
        page=pagination.page,
        page_size=pagination.page_size,
        run_id=run_id,
        severity=severity,
        task_name=task_name,
        search=search,
        sort_order=sort_order,
    )
    return PaginatedResponse(message="Run logs retrieved", data=data)
