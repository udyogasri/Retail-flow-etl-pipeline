"""Sales order transformation, standardization, deduplication, and validation."""

from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

from etl.common.hashing import compute_record_hash
from etl.extract.base import ExtractedBatch, ExtractedRecord
from etl.transform.column_mapper import normalize_row_keys
from etl.transform.utils import (
    ALLOWED_ORDER_STATUSES,
    QualityCheckSummary,
    RejectedRow,
    TransformResult,
    clean_str,
    parse_decimal,
    parse_int,
    parse_standard_datetime,
)


def transform_orders(batch: ExtractedBatch) -> TransformResult:
    """Standardize, deduplicate, and validate order lines before warehouse loading."""
    rejected: list[RejectedRow] = []
    candidates: list[tuple[ExtractedRecord, dict[str, Any]]] = []

    for rec in batch.records:
        row = normalize_row_keys(rec.raw_payload, "orders")
        errors: list[dict[str, Any]] = []

        order_id = clean_str(row.get("order_id"))
        customer_id = clean_str(row.get("customer_id"))
        product_id = clean_str(row.get("product_id"))
        if not order_id:
            errors.append({"field": "order_id", "error": "Missing order_id"})
        if not customer_id:
            errors.append({"field": "customer_id", "error": "Missing customer_id"})
        if not product_id:
            errors.append({"field": "product_id", "error": "Missing product_id"})

        order_dt = parse_standard_datetime(row.get("order_date"))
        if order_dt is None:
            errors.append({"field": "order_date", "error": f"Invalid order date: {row.get('order_date')!r}"})

        quantity = parse_int(row.get("quantity"))
        if quantity is None or quantity <= 0:
            errors.append({"field": "quantity", "error": f"Quantity must be positive integer: {row.get('quantity')!r}"})

        unit_price = parse_decimal(row.get("unit_price"))
        if unit_price is None or unit_price < Decimal("0.00"):
            errors.append({"field": "unit_price", "error": f"Invalid unit_price: {row.get('unit_price')!r}"})

        discount_amount = parse_decimal(row.get("discount_amount"), default=Decimal("0.00"))
        if discount_amount is None or discount_amount < Decimal("0.00"):
            errors.append(
                {
                    "field": "discount_amount",
                    "error": f"Invalid discount_amount: {row.get('discount_amount')!r}",
                }
            )

        tax_amount = parse_decimal(row.get("tax_amount"), default=Decimal("0.00"))
        if tax_amount is None or tax_amount < Decimal("0.00"):
            errors.append({"field": "tax_amount", "error": f"Invalid tax_amount: {row.get('tax_amount')!r}"})

        total_amount = parse_decimal(row.get("total_amount"))
        if row.get("total_amount") in (None, "") and (
            quantity is not None and unit_price is not None and discount_amount is not None and tax_amount is not None
        ):
            total_amount = (unit_price * quantity) - discount_amount + tax_amount

        if total_amount is None or total_amount < Decimal("0.00"):
            errors.append(
                {
                    "field": "total_amount",
                    "error": f"Invalid or negative order total: {row.get('total_amount')!r}",
                }
            )

        order_status = (clean_str(row.get("order_status")) or "completed").lower()
        if order_status not in ALLOWED_ORDER_STATUSES:
            errors.append({"field": "order_status", "error": f"Unsupported order_status: {order_status!r}"})

        updated_at = parse_standard_datetime(row.get("updated_at")) or order_dt or batch.extracted_at

        if errors:
            rejected.append(
                RejectedRow(
                    entity_name="orders",
                    source_name=batch.source_name,
                    source_row_number=rec.row_number,
                    rejection_stage="transformation",
                    rejection_reason="; ".join(e["error"] for e in errors),
                    validation_errors=errors,
                    raw_payload=rec.raw_payload,
                )
            )
            continue

        order_line_key = clean_str(row.get("order_line_key")) or f"{order_id}:{product_id}"
        currency = (clean_str(row.get("currency")) or "USD").upper()
        sales_channel = (clean_str(row.get("sales_channel")) or "web").lower()
        payment_method = clean_str(row.get("payment_method"))
        if payment_method:
            payment_method = payment_method.lower().replace(" ", "_")

        cleaned_doc: dict[str, Any] = {
            "order_line_key": order_line_key,
            "order_id": order_id,
            "customer_id": customer_id,
            "product_id": product_id,
            "order_timestamp": order_dt.astimezone(UTC),
            "order_date": order_dt.astimezone(UTC).date(),
            "quantity": quantity,
            "unit_price": unit_price,
            "discount_amount": discount_amount,
            "tax_amount": tax_amount,
            "total_amount": total_amount,
            "currency": currency,
            "order_status": order_status,
            "payment_method": payment_method,
            "sales_channel": sales_channel,
            "source_updated_at": updated_at.astimezone(UTC),
            "source_name": batch.source_name,
        }
        cleaned_doc["record_hash"] = compute_record_hash(cleaned_doc, ignore_keys={"source_name"})
        candidates.append((rec, cleaned_doc))

    deduped: dict[str, tuple[int, datetime, dict[str, Any]]] = {}
    duplicates_removed = 0
    for rec, doc in candidates:
        key = doc["order_line_key"]
        ts = doc["source_updated_at"]
        if key in deduped:
            duplicates_removed += 1
            prev_row, prev_ts, _ = deduped[key]
            if (ts, rec.row_number) >= (prev_ts, prev_row):
                deduped[key] = (rec.row_number, ts, doc)
        else:
            deduped[key] = (rec.row_number, ts, doc)

    valid = [entry[2] for entry in deduped.values()]
    checks = [
        QualityCheckSummary(
            entity_name="orders",
            check_name="order_amounts_dates_and_required_keys",
            check_type="range",
            status="passed" if not rejected else "warning",
            records_checked=len(batch.records),
            records_failed=len(rejected),
            details={"duplicates_removed": duplicates_removed, "valid_count": len(valid)},
        )
    ]

    return TransformResult(
        entity_name="orders",
        valid_records=valid,
        rejected_records=rejected,
        quality_checks=checks,
        duplicates_removed=duplicates_removed,
    )
