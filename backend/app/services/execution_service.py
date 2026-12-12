"""Service coordinating asynchronous ETL execution from FastAPI routes."""

import logging
import uuid
from datetime import date

from fastapi import BackgroundTasks
from sqlalchemy.orm import Session, sessionmaker

from app.core.exceptions import BadRequestError, ConflictError, NotFoundError
from app.models.operations import DataSource, PipelineRun
from app.repositories.pipeline_repo import PipelineRepository
from app.repositories.run_repo import RunRepository
from app.schemas.run import PipelineRunRead, PipelineRunTriggerRequest
from app.services.run_service import serialize_run
from etl.pipelines.runner import PipelineRunner

logger = logging.getLogger(__name__)


def _run_etl_in_background(
    session_factory: sessionmaker[Session],
    *,
    run_id: uuid.UUID,
    source_path_override: str | None,
    full_refresh: bool,
    backfill_start_date: date | None = None,
    backfill_end_date: date | None = None,
) -> None:
    """Background task target invoking the standalone ETL runner."""
    runner = PipelineRunner(session_factory=session_factory)
    try:
        runner.execute_existing_run(
            run_id=run_id,
            source_path_override=source_path_override,
            full_refresh=full_refresh,
            backfill_start_date=backfill_start_date,
            backfill_end_date=backfill_end_date,
        )
    except Exception:
        # PipelineRunner already records failed status, error_message, and stack trace in DB.
        logger.exception("Background ETL execution failed for run_id=%s", run_id)


class ExecutionService:
    """Triggers and retries ETL runs without embedding ETL logic in API handlers."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.pipeline_repo = PipelineRepository(db)
        self.run_repo = RunRepository(db)

    def _session_factory(self) -> sessionmaker[Session]:
        return sessionmaker(
            bind=self.db.get_bind(),
            autoflush=False,
            autocommit=False,
            expire_on_commit=False,
        )

    def trigger_pipeline(
        self,
        *,
        pipeline_id: uuid.UUID,
        request: PipelineRunTriggerRequest,
        background_tasks: BackgroundTasks,
    ) -> PipelineRunRead:
        pipeline = self.pipeline_repo.get_by_id(pipeline_id)
        if not pipeline:
            raise NotFoundError("Pipeline", pipeline_id)
        if not pipeline.is_active:
            raise BadRequestError(f"Pipeline '{pipeline.name}' is currently disabled.")

        source_path = request.source_path
        if request.source_id is not None:
            data_source = self.db.get(DataSource, request.source_id)
            if not data_source:
                raise NotFoundError("DataSource", request.source_id)
            source_path = data_source.file_path

        run = PipelineRun(
            run_id=uuid.uuid4(),
            pipeline_id=pipeline.id,
            source_id=request.source_id,
            trigger_type=request.trigger_type,
            status="pending",
            execution_metadata={
                "full_refresh": request.full_refresh,
                "source_path_override": source_path,
                "backfill_start_date": request.backfill_start_date.isoformat() if request.backfill_start_date else None,
                "backfill_end_date": request.backfill_end_date.isoformat() if request.backfill_end_date else None,
            },
        )
        self.db.add(run)
        self.db.commit()
        self.db.refresh(run)

        background_tasks.add_task(
            _run_etl_in_background,
            self._session_factory(),
            run_id=run.run_id,
            source_path_override=source_path,
            full_refresh=request.full_refresh,
            backfill_start_date=request.backfill_start_date,
            backfill_end_date=request.backfill_end_date,
        )

        # Reload with pipeline relationship for clean serialization
        loaded = self.run_repo.get_by_id(run.run_id)
        return serialize_run(loaded or run)

    def retry_run(
        self,
        *,
        run_id: uuid.UUID,
        background_tasks: BackgroundTasks,
    ) -> PipelineRunRead:
        previous = self.run_repo.get_by_id(run_id)
        if not previous:
            raise NotFoundError("PipelineRun", run_id)
        if previous.status in {"pending", "running", "retrying"}:
            raise ConflictError(f"Execution '{run_id}' is currently '{previous.status}' and cannot be retried yet.")

        meta = previous.execution_metadata or {}
        source_path = meta.get("source_path_override")
        full_refresh = bool(meta.get("full_refresh", False))
        b_start = date.fromisoformat(meta["backfill_start_date"]) if meta.get("backfill_start_date") else None
        b_end = date.fromisoformat(meta["backfill_end_date"]) if meta.get("backfill_end_date") else None

        retry_entry = PipelineRun(
            run_id=uuid.uuid4(),
            pipeline_id=previous.pipeline_id,
            parent_run_id=previous.run_id,
            source_id=previous.source_id,
            trigger_type="retry",
            status="pending",
            attempt_number=previous.attempt_number + 1,
            execution_metadata={
                "full_refresh": full_refresh,
                "source_path_override": source_path,
                "backfill_start_date": b_start.isoformat() if b_start else None,
                "backfill_end_date": b_end.isoformat() if b_end else None,
                "retried_from_run_id": str(previous.run_id),
            },
        )
        self.db.add(retry_entry)
        self.db.commit()
        self.db.refresh(retry_entry)

        background_tasks.add_task(
            _run_etl_in_background,
            self._session_factory(),
            run_id=retry_entry.run_id,
            source_path_override=source_path,
            full_refresh=full_refresh,
            backfill_start_date=b_start,
            backfill_end_date=b_end,
        )

        loaded = self.run_repo.get_by_id(retry_entry.run_id)
        return serialize_run(loaded or retry_entry)
