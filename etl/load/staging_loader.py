"""Idempotent transactional upsert loader for 'staging.*' tables."""

import uuid
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from etl.common.db import build_upsert_statement, iter_chunks
from etl.common.tables import stg_customers, stg_orders, stg_products


@dataclass(slots=True)
class LoadCounts:
    """Record counts distinguishing inserts, updates, and unchanged skips."""

    inserted: int = 0
    updated: int = 0
    unchanged: int = 0

    def __iadd__(self, other: "LoadCounts") -> "LoadCounts":
        self.inserted += other.inserted
        self.updated += other.updated
        self.unchanged += other.unchanged
        return self


STAGING_CONFIG = {
    "customers": (
        stg_customers,
        "customer_id",
        [
            "first_name",
            "last_name",
            "full_name",
            "email",
            "phone",
            "city",
            "state",
            "country",
            "segment",
            "source_updated_at",
            "record_hash",
            "last_run_id",
            "source_name",
        ],
    ),
    "products": (
        stg_products,
        "product_id",
        [
            "product_name",
            "category",
            "subcategory",
            "brand",
            "unit_price",
            "unit_cost",
            "is_active",
            "source_updated_at",
            "record_hash",
            "last_run_id",
            "source_name",
        ],
    ),
    "orders": (
        stg_orders,
        "order_line_key",
        [
            "order_id",
            "customer_id",
            "product_id",
            "order_timestamp",
            "order_date",
            "quantity",
            "unit_price",
            "discount_amount",
            "tax_amount",
            "total_amount",
            "currency",
            "order_status",
            "payment_method",
            "sales_channel",
            "source_updated_at",
            "record_hash",
            "last_run_id",
            "source_name",
        ],
    ),
}


def upsert_staging_records(
    session: Session,
    *,
    entity_name: str,
    records: list[dict[str, Any]],
    run_id: uuid.UUID,
) -> LoadCounts:
    """Upsert cleaned records into staging tables without redundant rewrites."""
    if not records:
        return LoadCounts()
    if entity_name not in STAGING_CONFIG:
        raise ValueError(f"Unsupported entity for staging load: {entity_name}")

    table, key_col, mutable_cols = STAGING_CONFIG[entity_name]
    dialect_name = session.get_bind().dialect.name
    now = datetime.now(UTC)

    keys = [rec[key_col] for rec in records]
    existing_rows = session.execute(
        select(table.c[key_col], table.c.record_hash).where(table.c[key_col].in_(keys))
    ).fetchall()
    existing_hashes = {row[0]: row[1] for row in existing_rows}

    counts = LoadCounts()
    to_upsert: list[dict[str, Any]] = []
    for rec in records:
        biz_key = rec[key_col]
        if biz_key not in existing_hashes:
            counts.inserted += 1
        elif existing_hashes[biz_key] != rec["record_hash"]:
            counts.updated += 1
        else:
            counts.unchanged += 1
            continue

        row_payload = {
            key_col: biz_key,
            **{col: rec.get(col) for col in mutable_cols if col != "last_run_id"},
            "last_run_id": run_id,
            "created_at": now,
            "updated_at": now,
        }
        to_upsert.append(row_payload)

    if to_upsert:
        stmt = build_upsert_statement(dialect_name, table)
        update_cols = {col: stmt.excluded[col] for col in mutable_cols}
        update_cols["updated_at"] = now
        upsert_stmt = stmt.on_conflict_do_update(
            index_elements=[key_col],
            set_=update_cols,
        )
        for chunk in iter_chunks(to_upsert, chunk_size=500):
            session.execute(upsert_stmt, list(chunk))

    return counts
