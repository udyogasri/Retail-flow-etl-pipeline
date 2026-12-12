"""Repository layer for data sources, quality checks, and rejected records."""

import uuid

from sqlalchemy import asc, desc, func, or_, select
from sqlalchemy.orm import Session

from app.models.operations import DataQualityResult, DataSource, RejectedRecord

SOURCE_SORT_COLS = {
    "uploaded_at": DataSource.uploaded_at,
    "original_filename": DataSource.original_filename,
    "file_size_bytes": DataSource.file_size_bytes,
    "processing_status": DataSource.processing_status,
}

REJECTED_SORT_COLS = {
    "rejected_at": RejectedRecord.rejected_at,
    "entity_name": RejectedRecord.entity_name,
    "rejection_stage": RejectedRecord.rejection_stage,
}

DQ_SORT_COLS = {
    "checked_at": DataQualityResult.checked_at,
    "entity_name": DataQualityResult.entity_name,
    "status": DataQualityResult.status,
    "records_failed": DataQualityResult.records_failed,
}


class DataRepository:
    """Queries and inserts for data ingestion and quality observability tables."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def create_source(self, source: DataSource) -> DataSource:
        self.db.add(source)
        self.db.commit()
        self.db.refresh(source)
        return source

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
    ) -> tuple[list[DataSource], int]:
        stmt = select(DataSource)
        count_stmt = select(func.count()).select_from(DataSource)

        filters = []
        if entity_type:
            filters.append(DataSource.entity_type == entity_type)
        if file_format:
            filters.append(DataSource.file_format == file_format)
        if processing_status:
            filters.append(DataSource.processing_status == processing_status)
        if search:
            term = f"%{search.strip()}%"
            filters.append(DataSource.original_filename.ilike(term))

        if filters:
            stmt = stmt.where(*filters)
            count_stmt = count_stmt.where(*filters)

        sort_col = SOURCE_SORT_COLS.get(sort_by, DataSource.uploaded_at)
        order_fn = asc if sort_order == "asc" else desc

        total = int(self.db.scalar(count_stmt) or 0)
        items = list(
            self.db.scalars(stmt.order_by(order_fn(sort_col)).offset((page - 1) * page_size).limit(page_size)).all()
        )
        return items, total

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
    ) -> tuple[list[RejectedRecord], int]:
        stmt = select(RejectedRecord)
        count_stmt = select(func.count()).select_from(RejectedRecord)

        filters = []
        if run_id:
            filters.append(RejectedRecord.run_id == run_id)
        if entity_name:
            filters.append(RejectedRecord.entity_name == entity_name)
        if rejection_stage:
            filters.append(RejectedRecord.rejection_stage == rejection_stage)
        if resolved is not None:
            filters.append(RejectedRecord.resolved == resolved)
        if search:
            term = f"%{search.strip()}%"
            filters.append(
                or_(
                    RejectedRecord.rejection_reason.ilike(term),
                    RejectedRecord.source_name.ilike(term),
                )
            )

        if filters:
            stmt = stmt.where(*filters)
            count_stmt = count_stmt.where(*filters)

        sort_col = REJECTED_SORT_COLS.get(sort_by, RejectedRecord.rejected_at)
        order_fn = asc if sort_order == "asc" else desc

        total = int(self.db.scalar(count_stmt) or 0)
        items = list(
            self.db.scalars(stmt.order_by(order_fn(sort_col)).offset((page - 1) * page_size).limit(page_size)).all()
        )
        return items, total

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
    ) -> tuple[list[DataQualityResult], int]:
        stmt = select(DataQualityResult)
        count_stmt = select(func.count()).select_from(DataQualityResult)

        filters = []
        if run_id:
            filters.append(DataQualityResult.run_id == run_id)
        if entity_name:
            filters.append(DataQualityResult.entity_name == entity_name)
        if status:
            filters.append(DataQualityResult.status == status)
        if check_type:
            filters.append(DataQualityResult.check_type == check_type)

        if filters:
            stmt = stmt.where(*filters)
            count_stmt = count_stmt.where(*filters)

        sort_col = DQ_SORT_COLS.get(sort_by, DataQualityResult.checked_at)
        order_fn = asc if sort_order == "asc" else desc

        total = int(self.db.scalar(count_stmt) or 0)
        items = list(
            self.db.scalars(stmt.order_by(order_fn(sort_col)).offset((page - 1) * page_size).limit(page_size)).all()
        )
        return items, total

    def get_quality_overview(self) -> dict[str, object]:
        total_checks = int(self.db.scalar(select(func.count()).select_from(DataQualityResult)) or 0)
        passed = int(
            self.db.scalar(
                select(func.count()).select_from(DataQualityResult).where(DataQualityResult.status == "passed")
            )
            or 0
        )
        failed = int(
            self.db.scalar(
                select(func.count()).select_from(DataQualityResult).where(DataQualityResult.status == "failed")
            )
            or 0
        )
        warning = int(
            self.db.scalar(
                select(func.count()).select_from(DataQualityResult).where(DataQualityResult.status == "warning")
            )
            or 0
        )
        rejected_total = int(self.db.scalar(select(func.count()).select_from(RejectedRecord)) or 0)

        reasons_rows = self.db.execute(
            select(
                RejectedRecord.rejection_stage,
                RejectedRecord.entity_name,
                func.count(RejectedRecord.id).label("count"),
            )
            .group_by(RejectedRecord.rejection_stage, RejectedRecord.entity_name)
            .order_by(desc(func.count(RejectedRecord.id)))
            .limit(10)
        ).fetchall()

        return {
            "total_checks": total_checks,
            "passed_checks": passed,
            "failed_checks": failed,
            "warning_checks": warning,
            "total_rejected_records": rejected_total,
            "rejection_reasons_breakdown": [{"stage": r[0], "entity": r[1], "count": int(r[2])} for r in reasons_rows],
        }
