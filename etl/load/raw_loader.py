"""Load untouched extracted batches into 'raw.*' tables."""

import uuid
from dataclasses import dataclass

from sqlalchemy import insert
from sqlalchemy.orm import Session

from etl.common.db import iter_chunks
from etl.common.tables import raw_customers, raw_orders, raw_products
from etl.extract.base import ExtractedBatch

RAW_TABLE_MAP = {
    "orders": raw_orders,
    "customers": raw_customers,
    "products": raw_products,
}


@dataclass(slots=True)
class RawLoadResult:
    """Lineage mapping from source row number to inserted raw record PK."""

    inserted_count: int
    row_id_by_row_number: dict[int, int]


def load_raw_batch(
    session: Session,
    *,
    entity_name: str,
    run_id: uuid.UUID,
    batch: ExtractedBatch,
    chunk_size: int = 500,
) -> RawLoadResult:
    """Persist immutable raw records in bounded chunks and return row_number -> raw.id map."""
    if entity_name not in RAW_TABLE_MAP:
        raise ValueError(f"Unsupported entity for raw loading: {entity_name}")
    table = RAW_TABLE_MAP[entity_name]
    if not batch.records:
        return RawLoadResult(inserted_count=0, row_id_by_row_number={})

    row_map: dict[int, int] = {}
    rows_to_insert = [
        {
            "run_id": run_id,
            "source_id": batch.source_id,
            "source_name": batch.source_name,
            "source_type": batch.source_type,
            "source_row_number": rec.row_number,
            "source_record_hash": rec.record_hash,
            "raw_payload": rec.raw_payload,
            "record_status": "extracted",
            "extracted_at": batch.extracted_at,
        }
        for rec in batch.records
    ]

    for chunk in iter_chunks(rows_to_insert, chunk_size=chunk_size):
        result = session.execute(
            insert(table).returning(table.c.id, table.c.source_row_number),
            list(chunk),
        )
        for inserted_id, src_row in result.fetchall():
            if src_row is not None:
                row_map[int(src_row)] = int(inserted_id)

    return RawLoadResult(inserted_count=len(rows_to_insert), row_id_by_row_number=row_map)
