"""Incremental watermark state management for safe, idempotent ETL reruns."""

import uuid
from dataclasses import dataclass
from datetime import UTC, datetime

from sqlalchemy import and_, case, func, select
from sqlalchemy.orm import Session

from etl.common.db import build_upsert_statement
from etl.common.tables import etl_watermarks


def ensure_utc(dt: datetime | None) -> datetime | None:
    """Normalize naive datetimes (e.g. from SQLite round-trips) to UTC."""
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


@dataclass(slots=True)
class WatermarkState:
    """Persisted incremental cursor for a pipeline/entity/source tuple."""

    last_watermark_value: str | None
    last_watermark_timestamp: datetime | None
    last_processed_file_checksum: str | None


class WatermarkManager:
    """Reads and monotonically advances ETL watermarks inside transactions."""

    def get_watermark(
        self,
        session: Session,
        *,
        pipeline_id: uuid.UUID,
        entity_name: str,
        source_name: str,
    ) -> WatermarkState | None:
        row = (
            session.execute(
                select(etl_watermarks).where(
                    and_(
                        etl_watermarks.c.pipeline_id == pipeline_id,
                        etl_watermarks.c.entity_name == entity_name,
                        etl_watermarks.c.source_name == source_name,
                    )
                )
            )
            .mappings()
            .first()
        )
        if row is None:
            return None
        return WatermarkState(
            last_watermark_value=row["last_watermark_value"],
            last_watermark_timestamp=ensure_utc(row["last_watermark_timestamp"]),
            last_processed_file_checksum=row["last_processed_file_checksum"],
        )

    def advance_watermark(
        self,
        session: Session,
        *,
        pipeline_id: uuid.UUID,
        entity_name: str,
        source_name: str,
        watermark_column: str,
        new_timestamp: datetime | None,
        file_checksum: str | None,
        run_id: uuid.UUID,
    ) -> datetime | None:
        """Upsert watermark monotonically so historical backfills never roll cursor backwards."""
        existing = self.get_watermark(
            session,
            pipeline_id=pipeline_id,
            entity_name=entity_name,
            source_name=source_name,
        )
        existing_ts = existing.last_watermark_timestamp if existing else None
        candidate_ts = ensure_utc(new_timestamp)

        effective_ts = candidate_ts
        if existing_ts is not None and candidate_ts is not None:
            effective_ts = max(existing_ts, candidate_ts)
        elif existing_ts is not None and candidate_ts is None:
            effective_ts = existing_ts

        now = datetime.now(UTC)
        dialect_name = session.get_bind().dialect.name
        stmt = build_upsert_statement(dialect_name, etl_watermarks)
        if dialect_name == "postgresql":
            atomic_ts = func.coalesce(
                func.greatest(
                    etl_watermarks.c.last_watermark_timestamp,
                    stmt.excluded.last_watermark_timestamp,
                ),
                etl_watermarks.c.last_watermark_timestamp,
                stmt.excluded.last_watermark_timestamp,
            )
            atomic_val = case(
                (
                    and_(
                        etl_watermarks.c.last_watermark_timestamp.is_not(None),
                        stmt.excluded.last_watermark_timestamp.is_not(None),
                        etl_watermarks.c.last_watermark_timestamp > stmt.excluded.last_watermark_timestamp,
                    ),
                    etl_watermarks.c.last_watermark_value,
                ),
                else_=func.coalesce(
                    stmt.excluded.last_watermark_value,
                    etl_watermarks.c.last_watermark_value,
                ),
            )
            atomic_checksum = func.coalesce(
                stmt.excluded.last_processed_file_checksum,
                etl_watermarks.c.last_processed_file_checksum,
            )
        else:
            atomic_ts = effective_ts
            atomic_val = effective_ts.isoformat() if effective_ts else None
            atomic_checksum = file_checksum or (existing.last_processed_file_checksum if existing else None)

        upsert_stmt = stmt.on_conflict_do_update(
            index_elements=["pipeline_id", "entity_name", "source_name"],
            set_={
                "watermark_column": watermark_column,
                "last_watermark_value": atomic_val,
                "last_watermark_timestamp": atomic_ts,
                "last_processed_file_checksum": atomic_checksum,
                "last_run_id": run_id,
                "updated_at": now,
            },
        )
        session.execute(
            upsert_stmt,
            [
                {
                    "pipeline_id": pipeline_id,
                    "entity_name": entity_name,
                    "source_name": source_name,
                    "watermark_column": watermark_column,
                    "last_watermark_value": candidate_ts.isoformat() if candidate_ts else None,
                    "last_watermark_timestamp": candidate_ts,
                    "last_processed_file_checksum": file_checksum,
                    "last_run_id": run_id,
                    "updated_at": now,
                }
            ],
        )
        return effective_ts
