"""Repository layer for operations.pipeline_runs."""

import uuid

from sqlalchemy import asc, desc, func, or_, select
from sqlalchemy.orm import Session, joinedload

from app.models.operations import PipelineRun, PipelineRunLog

RUN_SORT_COLUMNS = {
    "start_time": PipelineRun.start_time,
    "end_time": PipelineRun.end_time,
    "status": PipelineRun.status,
    "duration_seconds": PipelineRun.duration_seconds,
    "records_extracted": PipelineRun.records_extracted,
    "records_processed": PipelineRun.records_processed,
    "records_rejected": PipelineRun.records_rejected,
}


class RunRepository:
    """Data access helpers for pipeline execution records."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def list_runs(
        self,
        *,
        page: int = 1,
        page_size: int = 20,
        pipeline_id: uuid.UUID | None = None,
        status: str | None = None,
        trigger_type: str | None = None,
        sort_by: str = "start_time",
        sort_order: str = "desc",
    ) -> tuple[list[PipelineRun], int]:
        stmt = select(PipelineRun).options(joinedload(PipelineRun.pipeline))
        count_stmt = select(func.count()).select_from(PipelineRun)

        filters = []
        if pipeline_id:
            filters.append(PipelineRun.pipeline_id == pipeline_id)
        if status:
            filters.append(PipelineRun.status == status)
        if trigger_type:
            filters.append(PipelineRun.trigger_type == trigger_type)

        if filters:
            stmt = stmt.where(*filters)
            count_stmt = count_stmt.where(*filters)

        sort_col = RUN_SORT_COLUMNS.get(sort_by, PipelineRun.start_time)
        order_fn = asc if sort_order == "asc" else desc

        total = int(self.db.scalar(count_stmt) or 0)
        items = list(
            self.db.scalars(stmt.order_by(order_fn(sort_col)).offset((page - 1) * page_size).limit(page_size)).all()
        )
        return items, total

    def get_by_id(self, run_id: uuid.UUID) -> PipelineRun | None:
        stmt = select(PipelineRun).options(joinedload(PipelineRun.pipeline)).where(PipelineRun.run_id == run_id)
        return self.db.scalar(stmt)

    def list_logs(
        self,
        *,
        page: int = 1,
        page_size: int = 50,
        run_id: uuid.UUID | None = None,
        severity: str | None = None,
        task_name: str | None = None,
        search: str | None = None,
        sort_order: str = "desc",
    ) -> tuple[list[PipelineRunLog], int]:
        stmt = select(PipelineRunLog)
        count_stmt = select(func.count()).select_from(PipelineRunLog)

        filters = []
        if run_id:
            filters.append(PipelineRunLog.run_id == run_id)
        if severity:
            filters.append(PipelineRunLog.severity == severity.upper())
        if task_name:
            filters.append(PipelineRunLog.task_name.ilike(f"%{task_name.strip()}%"))
        if search:
            term = f"%{search.strip()}%"
            filters.append(
                or_(
                    PipelineRunLog.message.ilike(term),
                    PipelineRunLog.task_name.ilike(term),
                    PipelineRunLog.stack_trace.ilike(term),
                )
            )

        if filters:
            stmt = stmt.where(*filters)
            count_stmt = count_stmt.where(*filters)

        order_fn = asc if sort_order == "asc" else desc
        total = int(self.db.scalar(count_stmt) or 0)
        items = list(
            self.db.scalars(
                stmt.order_by(order_fn(PipelineRunLog.logged_at), order_fn(PipelineRunLog.id))
                .offset((page - 1) * page_size)
                .limit(page_size)
            ).all()
        )
        return items, total
