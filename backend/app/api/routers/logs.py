"""Global pipeline execution logs search endpoint."""

import uuid
from typing import Literal

from fastapi import APIRouter, Query

from app.api.deps import DbSession, PaginationDep
from app.schemas.common import PaginatedResponse, SortOrder
from app.schemas.run import PipelineRunLogRead
from app.services.run_service import RunService

router = APIRouter(prefix="/logs", tags=["Logs"])


@router.get(
    "",
    response_model=PaginatedResponse[PipelineRunLogRead],
    summary="Search and filter execution logs across all runs",
)
def list_all_logs(
    db: DbSession,
    pagination: PaginationDep,
    run_id: uuid.UUID | None = Query(default=None),
    severity: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] | None = Query(default=None),
    task_name: str | None = Query(default=None),
    search: str | None = Query(default=None),
    sort_order: SortOrder = Query(default="desc"),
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
    return PaginatedResponse(message="Logs retrieved", data=data)
