"""Unit tests for Phase 3 Pandera validation and retry utilities."""

from decimal import Decimal

import pytest

from etl.common.retry import retry_operation
from etl.validation.validator import validate_records_with_pandera


@pytest.mark.unit
def test_pandera_validation_separates_valid_and_invalid_rows() -> None:
    records = [
        {
            "order_line_key": "ORD-1:P1",
            "order_id": "ORD-1",
            "customer_id": "C1",
            "product_id": "P1",
            "quantity": 2,
            "unit_price": Decimal("25.00"),
            "discount_amount": Decimal("0.00"),
            "tax_amount": Decimal("4.00"),
            "total_amount": Decimal("54.00"),
            "order_status": "completed",
        },
        {
            "order_line_key": "ORD-2:P1",
            "order_id": "ORD-2",
            "customer_id": "C1",
            "product_id": "P1",
            "quantity": 1,
            "unit_price": Decimal("25.00"),
            "discount_amount": Decimal("0.00"),
            "tax_amount": Decimal("0.00"),
            "total_amount": Decimal("-10.00"),
            "order_status": "invalid_state",
        },
    ]

    valid, rejected, checks = validate_records_with_pandera(
        entity_name="orders",
        records=records,
        source_name="unit_orders.csv",
    )
    assert len(valid) == 1
    assert valid[0]["order_id"] == "ORD-1"
    assert len(rejected) == 1
    assert rejected[0].rejection_stage == "validation"
    assert any(c.status == "failed" and c.records_failed == 1 for c in checks)


@pytest.mark.unit
def test_retry_operation_retries_transient_errors_and_raises_after_exhaustion() -> None:
    attempts = {"n": 0}

    def flaky() -> str:
        attempts["n"] += 1
        if attempts["n"] < 3:
            raise RuntimeError("transient glitch")
        return "ok"

    assert retry_operation(flaky, max_attempts=3, base_delay_seconds=0.0) == "ok"
    assert attempts["n"] == 3

    def always_fails() -> None:
        raise ValueError("permanent")

    with pytest.raises(ValueError, match="permanent"):
        retry_operation(always_fails, max_attempts=2, base_delay_seconds=0.0)
