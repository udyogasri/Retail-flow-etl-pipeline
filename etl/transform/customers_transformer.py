"""Customer transformation, deduplication, and cleaning rules."""

from datetime import UTC, datetime
from typing import Any

from etl.common.hashing import compute_record_hash
from etl.extract.base import ExtractedBatch, ExtractedRecord
from etl.transform.column_mapper import normalize_row_keys
from etl.transform.utils import (
    QualityCheckSummary,
    RejectedRow,
    TransformResult,
    clean_str,
    normalize_and_validate_email,
    normalize_customer_name,
    parse_standard_datetime,
)


def transform_customers(batch: ExtractedBatch) -> TransformResult:
    """Clean, normalize, deduplicate, and validate extracted customer records."""
    rejected: list[RejectedRow] = []
    candidates: list[tuple[ExtractedRecord, dict[str, Any]]] = []

    for rec in batch.records:
        row = normalize_row_keys(rec.raw_payload, "customers")
        errors: list[dict[str, Any]] = []

        customer_id = clean_str(row.get("customer_id"))
        if not customer_id:
            errors.append({"field": "customer_id", "error": "Missing customer_id"})

        first_name = normalize_customer_name(row.get("first_name"))
        last_name = normalize_customer_name(row.get("last_name"))
        full_name = normalize_customer_name(row.get("full_name"))
        if not full_name:
            parts = [p for p in (first_name, last_name) if p]
            full_name = " ".join(parts) if parts else None
        if not full_name:
            errors.append({"field": "full_name", "error": "Missing customer name"})

        email, email_valid = normalize_and_validate_email(row.get("email"))
        if not email_valid:
            errors.append({"field": "email", "error": f"Invalid email format: {row.get('email')!r}"})

        updated_at = parse_standard_datetime(row.get("updated_at")) or batch.extracted_at
        if row.get("updated_at") and parse_standard_datetime(row.get("updated_at")) is None:
            errors.append({"field": "updated_at", "error": f"Unparseable timestamp: {row.get('updated_at')!r}"})

        if errors:
            rejected.append(
                RejectedRow(
                    entity_name="customers",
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
            "customer_id": customer_id,
            "first_name": first_name,
            "last_name": last_name,
            "full_name": full_name,
            "email": email,
            "phone": clean_str(row.get("phone")),
            "city": normalize_customer_name(row.get("city")),
            "state": clean_str(row.get("state")),
            "country": clean_str(row.get("country")) or "Unknown",
            "segment": normalize_customer_name(row.get("segment")) or "Consumer",
            "source_updated_at": updated_at.astimezone(UTC),
            "source_name": batch.source_name,
        }
        cleaned_doc["record_hash"] = compute_record_hash(cleaned_doc, ignore_keys={"source_name"})
        candidates.append((rec, cleaned_doc))

    # Deduplicate by customer_id keeping the record with the newest source_updated_at / row_number
    deduped: dict[str, tuple[int, datetime, dict[str, Any]]] = {}
    duplicates_removed = 0
    for rec, doc in candidates:
        cid = doc["customer_id"]
        ts = doc["source_updated_at"]
        if cid in deduped:
            duplicates_removed += 1
            prev_row, prev_ts, _ = deduped[cid]
            if (ts, rec.row_number) >= (prev_ts, prev_row):
                deduped[cid] = (rec.row_number, ts, doc)
        else:
            deduped[cid] = (rec.row_number, ts, doc)

    valid = [entry[2] for entry in deduped.values()]
    total_checked = len(batch.records)
    checks = [
        QualityCheckSummary(
            entity_name="customers",
            check_name="customer_required_fields_and_email",
            check_type="format",
            status="passed" if not rejected else "warning",
            records_checked=total_checked,
            records_failed=len(rejected),
            details={"duplicates_removed": duplicates_removed, "valid_count": len(valid)},
        )
    ]

    return TransformResult(
        entity_name="customers",
        valid_records=valid,
        rejected_records=rejected,
        quality_checks=checks,
        duplicates_removed=duplicates_removed,
    )
