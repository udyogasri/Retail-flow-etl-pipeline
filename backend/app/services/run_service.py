"""Business logic services for pipeline run inspection."""

import uuid

from sqlalchemy.orm import Session

from app.core.exceptions import NotFoundError
from app.models.operations import PipelineRun
from app.repositories.pipeline_repo import PipelineRepository
from app.repositories.run_repo import RunRepository
from app.schemas.common import PaginatedData
from app.schemas.run import PipelineRunLogRead, PipelineRunRead


def serialize_run(run: PipelineRun) -> PipelineRunRead:
    """Serialize ORM run alongside optional pipeline name."""
    dto = PipelineRunRead.model_validate(run)
    if run.pipeline is not None:
        dto.pipeline_name = run.pipeline.name
    return dto


class RunService:
    """Service layer encapsulating pipeline execution history queries."""

    def __init__(self, db: Session) -> None:
        self.run_repo = RunRepository(db)
        self.pipeline_repo = PipelineRepository(db)

    def list_runs(
        self,
        *,
        page: int,
        page_size: int,
        pipeline_id: uuid.UUID | None = None,
        status: str | None = None,
        trigger_type: str | None = None,
        sort_by: str = "start_time",
        sort_order: str = "desc",
    ) -> PaginatedData[PipelineRunRead]:
        if pipeline_id is not None and not self.pipeline_repo.get_by_id(pipeline_id):
            raise NotFoundError("Pipeline", pipeline_id)

        items, total = self.run_repo.list_runs(
            page=page,
            page_size=page_size,
            pipeline_id=pipeline_id,
            status=status,
            trigger_type=trigger_type,
            sort_by=sort_by,
            sort_order=sort_order,
        )
        return PaginatedData.build(
            items=[serialize_run(item) for item in items],
            total=total,
            page=page,
            page_size=page_size,
        )

    def get_run(self, run_id: uuid.UUID) -> PipelineRunRead:
        run = self.run_repo.get_by_id(run_id)
        if not run:
            raise NotFoundError("PipelineRun", run_id)
        return serialize_run(run)

    def list_logs(
        self,
        *,
        page: int,
        page_size: int,
        run_id: uuid.UUID | None = None,
        severity: str | None = None,
        task_name: str | None = None,
        search: str | None = None,
        sort_order: str = "asc",
    ) -> PaginatedData[PipelineRunLogRead]:
        if run_id is not None and not self.run_repo.get_by_id(run_id):
            raise NotFoundError("PipelineRun", run_id)

        items, total = self.run_repo.list_logs(
            page=page,
            page_size=page_size,
            run_id=run_id,
            severity=severity,
            task_name=task_name,
            search=search,
            sort_order=sort_order,
        )
        return PaginatedData.build(
            items=[PipelineRunLogRead.model_validate(item) for item in items],
            total=total,
            page=page,
            page_size=page_size,
        )
