"""Product transformation, deduplication, and pricing validation rules."""

from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

from etl.common.hashing import compute_record_hash
from etl.extract.base import ExtractedBatch, ExtractedRecord
from etl.transform.column_mapper import normalize_row_keys
from etl.transform.utils import (
    QualityCheckSummary,
    RejectedRow,
    TransformResult,
    clean_str,
    normalize_customer_name,
    parse_bool,
    parse_decimal,
    parse_standard_datetime,
)


def transform_products(batch: ExtractedBatch) -> TransformResult:
    """Clean, normalize, deduplicate, and validate product catalog records."""
    rejected: list[RejectedRow] = []
    candidates: list[tuple[ExtractedRecord, dict[str, Any]]] = []

    for rec in batch.records:
        row = normalize_row_keys(rec.raw_payload, "products")
        errors: list[dict[str, Any]] = []

        product_id = clean_str(row.get("product_id"))
        if not product_id:
            errors.append({"field": "product_id", "error": "Missing product_id"})

        product_name = clean_str(row.get("product_name"))
        if not product_name:
            errors.append({"field": "product_name", "error": "Missing product_name"})

        category = normalize_customer_name(row.get("category")) or "Uncategorized"
        unit_price = parse_decimal(row.get("unit_price"))
        if unit_price is None or unit_price < Decimal("0.00"):
            errors.append(
                {"field": "unit_price", "error": f"Invalid or negative unit_price: {row.get('unit_price')!r}"}
            )

        unit_cost = parse_decimal(row.get("unit_cost"), default=Decimal("0.00"))
        if unit_cost is None or unit_cost < Decimal("0.00"):
            errors.append({"field": "unit_cost", "error": f"Invalid or negative unit_cost: {row.get('unit_cost')!r}"})

        updated_at = parse_standard_datetime(row.get("updated_at")) or batch.extracted_at
        if row.get("updated_at") and parse_standard_datetime(row.get("updated_at")) is None:
            errors.append({"field": "updated_at", "error": f"Unparseable timestamp: {row.get('updated_at')!r}"})

        if errors:
            rejected.append(
                RejectedRow(
                    entity_name="products",
                    source_name=batch.source_name,
                    source_row_number=rec.row_number,
                    rejection_stage="transformation",
                    rejection_reason="; ".join(e["error"] for e in errors),
                    validation_errors=errors,
                    raw_payload=rec.raw_payload,
                )
            )
            continue

        cleaned_doc: dict[str, Any] = {
            "product_id": product_id,
            "product_name": " ".join(product_name.split()),
            "category": category,
            "subcategory": normalize_customer_name(row.get("subcategory")),
            "brand": clean_str(row.get("brand")),
            "unit_price": unit_price,
            "unit_cost": unit_cost,
            "is_active": parse_bool(row.get("is_active"), default=True),
            "source_updated_at": updated_at.astimezone(UTC),
            "source_name": batch.source_name,
        }
        cleaned_doc["record_hash"] = compute_record_hash(cleaned_doc, ignore_keys={"source_name"})
        candidates.append((rec, cleaned_doc))

    deduped: dict[str, tuple[int, datetime, dict[str, Any]]] = {}
    duplicates_removed = 0
    for rec, doc in candidates:
        pid = doc["product_id"]
        ts = doc["source_updated_at"]
        if pid in deduped:
            duplicates_removed += 1
            prev_row, prev_ts, _ = deduped[pid]
            if (ts, rec.row_number) >= (prev_ts, prev_row):
                deduped[pid] = (rec.row_number, ts, doc)
        else:
            deduped[pid] = (rec.row_number, ts, doc)

    valid = [entry[2] for entry in deduped.values()]
    checks = [
        QualityCheckSummary(
            entity_name="products",
            check_name="product_pricing_and_required_fields",
            check_type="range",
            status="passed" if not rejected else "warning",
            records_checked=len(batch.records),
            records_failed=len(rejected),
            details={"duplicates_removed": duplicates_removed, "valid_count": len(valid)},
        )
    ]

    return TransformResult(
        entity_name="products",
        valid_records=valid,
        rejected_records=rejected,
        quality_checks=checks,
        duplicates_removed=duplicates_removed,
    )
