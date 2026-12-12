"""Repository layer for operations.pipeline_config."""

import uuid

from sqlalchemy import asc, desc, func, or_, select
from sqlalchemy.orm import Session

from app.models.operations import PipelineConfig
from app.schemas.pipeline import PipelineCreate, PipelineUpdate

PIPELINE_SORT_COLUMNS = {
    "name": PipelineConfig.name,
    "pipeline_type": PipelineConfig.pipeline_type,
    "source_type": PipelineConfig.source_type,
    "created_at": PipelineConfig.created_at,
    "updated_at": PipelineConfig.updated_at,
    "is_active": PipelineConfig.is_active,
}


class PipelineRepository:
    """Data access helpers for pipeline configurations."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def list_pipelines(
        self,
        *,
        page: int = 1,
        page_size: int = 20,
        search: str | None = None,
        pipeline_type: str | None = None,
        source_type: str | None = None,
        is_active: bool | None = None,
        sort_by: str = "created_at",
        sort_order: str = "desc",
    ) -> tuple[list[PipelineConfig], int]:
        stmt = select(PipelineConfig)
        count_stmt = select(func.count()).select_from(PipelineConfig)

        filters = []
        if search:
            term = f"%{search.strip()}%"
            filters.append(
                or_(
                    PipelineConfig.name.ilike(term),
                    PipelineConfig.description.ilike(term),
                )
            )
        if pipeline_type:
            filters.append(PipelineConfig.pipeline_type == pipeline_type)
        if source_type:
            filters.append(PipelineConfig.source_type == source_type)
        if is_active is not None:
            filters.append(PipelineConfig.is_active == is_active)

        if filters:
            stmt = stmt.where(*filters)
            count_stmt = count_stmt.where(*filters)

        sort_col = PIPELINE_SORT_COLUMNS.get(sort_by, PipelineConfig.created_at)
        order_fn = asc if sort_order == "asc" else desc

        total = int(self.db.scalar(count_stmt) or 0)
        items = list(
            self.db.scalars(stmt.order_by(order_fn(sort_col)).offset((page - 1) * page_size).limit(page_size)).all()
        )
        return items, total

    def get_by_id(self, pipeline_id: uuid.UUID) -> PipelineConfig | None:
        return self.db.get(PipelineConfig, pipeline_id)

    def get_by_name(self, name: str) -> PipelineConfig | None:
        return self.db.scalar(select(PipelineConfig).where(PipelineConfig.name == name))

    def create(self, payload: PipelineCreate) -> PipelineConfig:
        pipeline = PipelineConfig(**payload.model_dump())
        self.db.add(pipeline)
        self.db.commit()
        self.db.refresh(pipeline)
        return pipeline

    def update(self, pipeline: PipelineConfig, payload: PipelineUpdate) -> PipelineConfig:
        updates = payload.model_dump(exclude_unset=True)
        for field, value in updates.items():
            setattr(pipeline, field, value)
        self.db.commit()
        self.db.refresh(pipeline)
        return pipeline
