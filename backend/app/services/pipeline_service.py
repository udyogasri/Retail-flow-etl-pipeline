"""Business logic services for pipeline configuration management."""

import uuid

from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, NotFoundError
from app.models.operations import PipelineConfig
from app.repositories.pipeline_repo import PipelineRepository
from app.schemas.common import PaginatedData
from app.schemas.pipeline import PipelineCreate, PipelineRead, PipelineUpdate


class PipelineService:
    """Service layer encapsulating pipeline configuration workflows."""

    def __init__(self, db: Session) -> None:
        self.repo = PipelineRepository(db)

    def list_pipelines(
        self,
        *,
        page: int,
        page_size: int,
        search: str | None = None,
        pipeline_type: str | None = None,
        source_type: str | None = None,
        is_active: bool | None = None,
        sort_by: str = "created_at",
        sort_order: str = "desc",
    ) -> PaginatedData[PipelineRead]:
        items, total = self.repo.list_pipelines(
            page=page,
            page_size=page_size,
            search=search,
            pipeline_type=pipeline_type,
            source_type=source_type,
            is_active=is_active,
            sort_by=sort_by,
            sort_order=sort_order,
        )
        serialized = [PipelineRead.model_validate(item) for item in items]
        return PaginatedData.build(items=serialized, total=total, page=page, page_size=page_size)

    def get_pipeline(self, pipeline_id: uuid.UUID) -> PipelineConfig:
        pipeline = self.repo.get_by_id(pipeline_id)
        if not pipeline:
            raise NotFoundError("Pipeline", pipeline_id)
        return pipeline

    def create_pipeline(self, payload: PipelineCreate) -> PipelineRead:
        if self.repo.get_by_name(payload.name):
            raise ConflictError(f"A pipeline named '{payload.name}' already exists.")
        created = self.repo.create(payload)
        return PipelineRead.model_validate(created)

    def update_pipeline(self, pipeline_id: uuid.UUID, payload: PipelineUpdate) -> PipelineRead:
        pipeline = self.get_pipeline(pipeline_id)
        if payload.name and payload.name != pipeline.name:
            existing = self.repo.get_by_name(payload.name)
            if existing and existing.id != pipeline_id:
                raise ConflictError(f"A pipeline named '{payload.name}' already exists.")
        updated = self.repo.update(pipeline, payload)
        return PipelineRead.model_validate(updated)
