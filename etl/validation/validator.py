"""Run Pandera validation contracts and split valid vs quarantined rows."""

from collections import defaultdict
from typing import Any

import pandas as pd
import pandera.errors as pa_errors

from etl.transform.utils import QualityCheckSummary, RejectedRow
from etl.validation.schemas import SCHEMA_REGISTRY


def validate_records_with_pandera(
    *,
    entity_name: str,
    records: list[dict[str, Any]],
    source_name: str,
) -> tuple[list[dict[str, Any]], list[RejectedRow], list[QualityCheckSummary]]:
    """Validate transformed records against Pandera contracts without halting good rows."""
    if not records:
        return (
            [],
            [],
            [
                QualityCheckSummary(
                    entity_name=entity_name,
                    check_name=f"{entity_name}_pandera_contract",
                    check_type="schema",
                    status="passed",
                    records_checked=0,
                    records_failed=0,
                )
            ],
        )

    schema = SCHEMA_REGISTRY.get(entity_name)
    if schema is None:
        raise ValueError(f"No Pandera schema registered for entity '{entity_name}'")

    # Build a flat inspection DataFrame so Decimal/datetime objects preserve precision in original dicts.
    df = pd.DataFrame(records)
    for col in ("unit_price", "unit_cost", "discount_amount", "tax_amount", "total_amount"):
        if col in df.columns:
            df[col] = df[col].astype(float)

    failed_by_idx: dict[int, list[dict[str, Any]]] = defaultdict(list)
    try:
        schema.validate(df, lazy=True)
    except pa_errors.SchemaErrors as exc:
        for _, case in exc.failure_cases.iterrows():
            idx = case.get("index")
            col = str(case.get("column") or "dataframe")
            check_desc = str(case.get("check") or "schema_check")
            failure_val = case.get("failure_case")
            if idx is not None and isinstance(idx, (int, float)) and not pd.isna(idx):
                failed_by_idx[int(idx)].append(
                    {
                        "field": col,
                        "check": check_desc,
                        "value": None if pd.isna(failure_val) else str(failure_val),
                    }
                )

    passing: list[dict[str, Any]] = []
    rejected: list[RejectedRow] = []
    for idx, rec in enumerate(records):
        if idx in failed_by_idx:
            errs = failed_by_idx[idx]
            rejected.append(
                RejectedRow(
                    entity_name=entity_name,
                    source_name=source_name,
                    source_row_number=0,
                    rejection_stage="validation",
                    rejection_reason="; ".join(f"{e['field']}: {e['check']}" for e in errs),
                    validation_errors=errs,
                    raw_payload={k: str(v) for k, v in rec.items()},
                )
            )
        else:
            passing.append(rec)

    total = len(records)
    failed_count = len(rejected)
    checks = [
        QualityCheckSummary(
            entity_name=entity_name,
            check_name=f"{entity_name}_pandera_contract",
            check_type="schema",
            status="passed" if failed_count == 0 else "failed",
            records_checked=total,
            records_failed=failed_count,
            details={"passed_rows": len(passing)},
        ),
        QualityCheckSummary(
            entity_name=entity_name,
            check_name=f"{entity_name}_business_key_uniqueness",
            check_type="uniqueness",
            status="passed" if failed_count == 0 else "warning",
            records_checked=total,
            records_failed=sum(1 for errs in failed_by_idx.values() if any("unique" in e["check"] for e in errs)),
        ),
    ]
    return passing, rejected, checks
