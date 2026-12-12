"""Idempotent star-schema loader for 'analytics.*' dimension and fact tables."""

import uuid
from datetime import UTC, date, datetime
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from etl.common.db import build_upsert_statement, iter_chunks
from etl.common.hashing import compute_record_hash
from etl.common.tables import dim_customer, dim_date, dim_product, fact_sales
from etl.load.staging_loader import LoadCounts
from etl.transform.utils import QualityCheckSummary, RejectedRow


def ensure_dim_dates(session: Session, order_dates: set[date]) -> int:
    """Insert any missing calendar dates referenced by incoming facts."""
    if not order_dates:
        return 0
    date_keys = {int(d.strftime("%Y%m%d")): d for d in order_dates}
    existing = set(
        session.scalars(select(dim_date.c.date_key).where(dim_date.c.date_key.in_(list(date_keys.keys())))).all()
    )
    missing_rows = []
    for key, d in date_keys.items():
        if key not in existing:
            missing_rows.append(
                {
                    "date_key": key,
                    "full_date": d,
                    "year": d.year,
                    "quarter": (d.month - 1) // 3 + 1,
                    "month": d.month,
                    "month_name": d.strftime("%B"),
                    "week_of_year": d.isocalendar().week,
                    "day_of_month": d.day,
                    "day_of_week": d.isoweekday(),
                    "day_name": d.strftime("%A"),
                    "is_weekend": d.isoweekday() >= 6,
                }
            )
    if missing_rows:
        dialect_name = session.get_bind().dialect.name
        stmt = build_upsert_statement(dialect_name, dim_date).on_conflict_do_nothing(index_elements=["date_key"])
        session.execute(stmt, missing_rows)
    return len(missing_rows)


def upsert_dim_customers(
    session: Session,
    *,
    records: list[dict[str, Any]],
    run_id: uuid.UUID,
) -> LoadCounts:
    """Upsert customer dimension rows with Type-1 SCD change detection."""
    if not records:
        return LoadCounts()

    dialect_name = session.get_bind().dialect.name
    now = datetime.now(UTC)
    ids = [r["customer_id"] for r in records]
    existing_rows = session.execute(
        select(dim_customer.c.customer_id, dim_customer.c.record_hash).where(dim_customer.c.customer_id.in_(ids))
    ).fetchall()
    existing_hashes = {row[0]: row[1] for row in existing_rows}

    counts = LoadCounts()
    rows_to_upsert: list[dict[str, Any]] = []
    for rec in records:
        cid = rec["customer_id"]
        if cid not in existing_hashes:
            counts.inserted += 1
        elif existing_hashes[cid] != rec["record_hash"]:
            counts.updated += 1
        else:
            counts.unchanged += 1
            continue

        rows_to_upsert.append(
            {
                "customer_id": cid,
                "full_name": rec["full_name"],
                "email": rec["email"],
                "phone": rec.get("phone"),
                "city": rec.get("city"),
                "state": rec.get("state"),
                "country": rec.get("country") or "Unknown",
                "segment": rec.get("segment"),
                "first_seen_at": rec["source_updated_at"],
                "last_updated_at": rec["source_updated_at"],
                "record_hash": rec["record_hash"],
                "last_run_id": run_id,
                "created_at": now,
                "updated_at": now,
            }
        )

    if rows_to_upsert:
        stmt = build_upsert_statement(dialect_name, dim_customer)
        upsert_stmt = stmt.on_conflict_do_update(
            index_elements=["customer_id"],
            set_={
                "full_name": stmt.excluded.full_name,
                "email": stmt.excluded.email,
                "phone": stmt.excluded.phone,
                "city": stmt.excluded.city,
                "state": stmt.excluded.state,
                "country": stmt.excluded.country,
                "segment": stmt.excluded.segment,
                "last_updated_at": stmt.excluded.last_updated_at,
                "record_hash": stmt.excluded.record_hash,
                "last_run_id": stmt.excluded.last_run_id,
                "updated_at": now,
            },
        )
        for chunk in iter_chunks(rows_to_upsert, chunk_size=500):
            session.execute(upsert_stmt, list(chunk))
    return counts


def upsert_dim_products(
    session: Session,
    *,
    records: list[dict[str, Any]],
    run_id: uuid.UUID,
) -> LoadCounts:
    """Upsert product dimension rows with computed margin_amount."""
    if not records:
        return LoadCounts()

    dialect_name = session.get_bind().dialect.name
    now = datetime.now(UTC)
    ids = [r["product_id"] for r in records]
    existing_rows = session.execute(
        select(dim_product.c.product_id, dim_product.c.record_hash).where(dim_product.c.product_id.in_(ids))
    ).fetchall()
    existing_hashes = {row[0]: row[1] for row in existing_rows}

    counts = LoadCounts()
    rows_to_upsert: list[dict[str, Any]] = []
    for rec in records:
        pid = rec["product_id"]
        if pid not in existing_hashes:
            counts.inserted += 1
        elif existing_hashes[pid] != rec["record_hash"]:
            counts.updated += 1
        else:
            counts.unchanged += 1
            continue

        unit_price = Decimal(rec["unit_price"])
        unit_cost = Decimal(rec["unit_cost"])
        margin = (unit_price - unit_cost).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

        rows_to_upsert.append(
            {
                "product_id": pid,
                "product_name": rec["product_name"],
                "category": rec["category"],
                "subcategory": rec.get("subcategory"),
                "brand": rec.get("brand"),
                "unit_price": unit_price,
                "unit_cost": unit_cost,
                "margin_amount": margin,
                "is_active": rec.get("is_active", True),
                "record_hash": rec["record_hash"],
                "last_run_id": run_id,
                "created_at": now,
                "updated_at": now,
            }
        )

    if rows_to_upsert:
        stmt = build_upsert_statement(dialect_name, dim_product)
        upsert_stmt = stmt.on_conflict_do_update(
            index_elements=["product_id"],
            set_={
                "product_name": stmt.excluded.product_name,
                "category": stmt.excluded.category,
                "subcategory": stmt.excluded.subcategory,
                "brand": stmt.excluded.brand,
                "unit_price": stmt.excluded.unit_price,
                "unit_cost": stmt.excluded.unit_cost,
                "margin_amount": stmt.excluded.margin_amount,
                "is_active": stmt.excluded.is_active,
                "record_hash": stmt.excluded.record_hash,
                "last_run_id": stmt.excluded.last_run_id,
                "updated_at": now,
            },
        )
        for chunk in iter_chunks(rows_to_upsert, chunk_size=500):
            session.execute(upsert_stmt, list(chunk))
    return counts


def upsert_fact_sales(
    session: Session,
    *,
    records: list[dict[str, Any]],
    run_id: uuid.UUID,
) -> tuple[LoadCounts, list[RejectedRow], QualityCheckSummary]:
    """Load order lines into fact_sales, quarantining orphan dimension references."""
    if not records:
        return (
            LoadCounts(),
            [],
            QualityCheckSummary(
                entity_name="orders",
                check_name="fact_sales_referential_integrity",
                check_type="referential_integrity",
                status="passed",
                records_checked=0,
                records_failed=0,
            ),
        )

    customer_ids = list({r["customer_id"] for r in records})
    product_ids = list({r["product_id"] for r in records})

    customer_map = {
        row[0]: row[1]
        for row in session.execute(
            select(dim_customer.c.customer_id, dim_customer.c.customer_key).where(
                dim_customer.c.customer_id.in_(customer_ids)
            )
        ).fetchall()
    }
    product_map = {
        row[0]: (row[1], Decimal(str(row[2])))
        for row in session.execute(
            select(dim_product.c.product_id, dim_product.c.product_key, dim_product.c.unit_cost).where(
                dim_product.c.product_id.in_(product_ids)
            )
        ).fetchall()
    }

    ensure_dim_dates(session, {r["order_date"] for r in records})

    line_keys = [r["order_line_key"] for r in records]
    existing_facts = {
        row[0]: row[1]
        for row in session.execute(
            select(fact_sales.c.order_line_key, fact_sales.c.record_hash).where(
                fact_sales.c.order_line_key.in_(line_keys)
            )
        ).fetchall()
    }

    counts = LoadCounts()
    referential_rejections: list[RejectedRow] = []
    rows_to_upsert: list[dict[str, Any]] = []
    now = datetime.now(UTC)

    for rec in records:
        ref_errors: list[dict[str, Any]] = []
        cust_key = customer_map.get(rec["customer_id"])
        prod_info = product_map.get(rec["product_id"])
        if cust_key is None:
            ref_errors.append(
                {
                    "field": "customer_id",
                    "error": f"Unknown customer_id reference '{rec['customer_id']}'",
                }
            )
        if prod_info is None:
            ref_errors.append(
                {
                    "field": "product_id",
                    "error": f"Unknown product_id reference '{rec['product_id']}'",
                }
            )

        if ref_errors:
            referential_rejections.append(
                RejectedRow(
                    entity_name="orders",
                    source_name=rec["source_name"],
                    source_row_number=0,
                    rejection_stage="referential_check",
                    rejection_reason="; ".join(e["error"] for e in ref_errors),
                    validation_errors=ref_errors,
                    raw_payload={
                        "order_id": rec["order_id"],
                        "customer_id": rec["customer_id"],
                        "product_id": rec["product_id"],
                        "order_date": str(rec["order_date"]),
                        "total_amount": str(rec["total_amount"]),
                    },
                )
            )
            continue

        prod_key, unit_cost = prod_info
        qty = int(rec["quantity"])
        unit_price = Decimal(rec["unit_price"])
        discount = Decimal(rec["discount_amount"])
        tax = Decimal(rec["tax_amount"])
        gross_amount = (unit_price * qty).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        net_revenue = max(Decimal("0.00"), (gross_amount - discount)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        cost_amount = (unit_cost * qty).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        profit_amount = (net_revenue - cost_amount).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        date_key = int(rec["order_date"].strftime("%Y%m%d"))

        fact_doc = {
            "order_line_key": rec["order_line_key"],
            "order_id": rec["order_id"],
            "date_key": date_key,
            "customer_key": cust_key,
            "product_key": prod_key,
            "order_timestamp": rec["order_timestamp"],
            "quantity": qty,
            "unit_price": unit_price,
            "discount_amount": discount,
            "tax_amount": tax,
            "gross_amount": gross_amount,
            "net_revenue": net_revenue,
            "cost_amount": cost_amount,
            "profit_amount": profit_amount,
            "order_status": rec["order_status"],
            "sales_channel": rec["sales_channel"],
            "payment_method": rec.get("payment_method"),
            "source_name": rec["source_name"],
        }
        fact_hash = compute_record_hash(fact_doc, ignore_keys={"source_name"})
        fact_doc["record_hash"] = fact_hash

        oline_key = rec["order_line_key"]
        if oline_key not in existing_facts:
            counts.inserted += 1
        elif existing_facts[oline_key] != fact_hash:
            counts.updated += 1
        else:
            counts.unchanged += 1
            continue

        fact_doc["last_run_id"] = run_id
        fact_doc["created_at"] = now
        fact_doc["updated_at"] = now
        rows_to_upsert.append(fact_doc)

    if rows_to_upsert:
        dialect_name = session.get_bind().dialect.name
        stmt = build_upsert_statement(dialect_name, fact_sales)
        upsert_stmt = stmt.on_conflict_do_update(
            index_elements=["order_line_key"],
            set_={
                "order_id": stmt.excluded.order_id,
                "date_key": stmt.excluded.date_key,
                "customer_key": stmt.excluded.customer_key,
                "product_key": stmt.excluded.product_key,
                "order_timestamp": stmt.excluded.order_timestamp,
                "quantity": stmt.excluded.quantity,
                "unit_price": stmt.excluded.unit_price,
                "discount_amount": stmt.excluded.discount_amount,
                "tax_amount": stmt.excluded.tax_amount,
                "gross_amount": stmt.excluded.gross_amount,
                "net_revenue": stmt.excluded.net_revenue,
                "cost_amount": stmt.excluded.cost_amount,
                "profit_amount": stmt.excluded.profit_amount,
                "order_status": stmt.excluded.order_status,
                "sales_channel": stmt.excluded.sales_channel,
                "payment_method": stmt.excluded.payment_method,
                "source_name": stmt.excluded.source_name,
                "record_hash": stmt.excluded.record_hash,
                "last_run_id": stmt.excluded.last_run_id,
                "updated_at": now,
            },
        )
        for chunk in iter_chunks(rows_to_upsert, chunk_size=500):
            session.execute(upsert_stmt, list(chunk))

    ref_check = QualityCheckSummary(
        entity_name="orders",
        check_name="fact_sales_referential_integrity",
        check_type="referential_integrity",
        status="passed" if not referential_rejections else "warning",
        records_checked=len(records),
        records_failed=len(referential_rejections),
        details={"missing_dimension_references": len(referential_rejections)},
    )
    return counts, referential_rejections, ref_check
