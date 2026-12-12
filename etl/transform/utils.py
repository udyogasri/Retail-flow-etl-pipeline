"""Shared transformation helpers and validation outcome containers."""

import re
from dataclasses import dataclass, field
from datetime import UTC, datetime
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from typing import Any

from dateutil import parser as date_parser

EMAIL_PATTERN = re.compile(r"^[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}$")
ALLOWED_ORDER_STATUSES = {
    "pending",
    "processing",
    "shipped",
    "completed",
    "cancelled",
    "refunded",
}


@dataclass(slots=True)
class RejectedRow:
    """Record quarantined during transformation or validation."""

    entity_name: str
    source_name: str
    source_row_number: int
    rejection_stage: str
    rejection_reason: str
    validation_errors: list[dict[str, Any]]
    raw_payload: dict[str, Any]


@dataclass(slots=True)
class QualityCheckSummary:
    """Summary of a single data quality assertion executed during ETL."""

    entity_name: str
    check_name: str
    check_type: str
    status: str
    records_checked: int
    records_failed: int
    details: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class TransformResult:
    """Split output separating clean records, rejected rows, and quality summaries."""

    entity_name: str
    valid_records: list[dict[str, Any]]
    rejected_records: list[RejectedRow]
    quality_checks: list[QualityCheckSummary] = field(default_factory=list)
    duplicates_removed: int = 0


def clean_str(value: Any) -> str | None:
    """Trim whitespace and convert empty/null-like tokens to None."""
    if value is None:
        return None
    text = str(value).strip()
    if text.lower() in {"", "null", "none", "nan", "n/a", "na"}:
        return None
    return text


def normalize_customer_name(raw_name: Any) -> str | None:
    """Collapse repeated whitespace and convert names cleanly to Title Case."""
    cleaned = clean_str(raw_name)
    if not cleaned:
        return None
    collapsed = " ".join(cleaned.split())
    return collapsed.title()


def normalize_and_validate_email(raw_email: Any) -> tuple[str | None, bool]:
    """Lowercase/trim email address and check standard RFC-like format."""
    cleaned = clean_str(raw_email)
    if not cleaned:
        return None, False
    lowered = cleaned.lower()
    return lowered, bool(EMAIL_PATTERN.match(lowered))


def parse_standard_datetime(value: Any) -> datetime | None:
    """Parse heterogeneous date/datetime strings into timezone-aware UTC datetimes."""
    cleaned = clean_str(value)
    if not cleaned:
        return None
    try:
        dt = date_parser.parse(cleaned, dayfirst=False)
    except (ValueError, TypeError, OverflowError):
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


def parse_decimal(value: Any, *, default: Decimal | None = None) -> Decimal | None:
    """Parse numeric string or number into 2-decimal-place Decimal."""
    cleaned = clean_str(value)
    if cleaned is None:
        return default
    normalized = cleaned.replace("$", "").replace(",", "")
    try:
        dec = Decimal(normalized)
        if not dec.is_finite():
            return None
        return dec.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    except (InvalidOperation, ValueError):
        return None


def parse_int(value: Any) -> int | None:
    """Parse integer values cleanly, rejecting floats with fractional parts or strings."""
    cleaned = clean_str(value)
    if cleaned is None:
        return None
    try:
        dec = Decimal(cleaned)
        if dec != int(dec):
            return None
        return int(dec)
    except (InvalidOperation, ValueError):
        return None


def parse_bool(value: Any, *, default: bool = True) -> bool:
    """Parse common boolean tokens safely."""
    if isinstance(value, bool):
        return value
    cleaned = clean_str(value)
    if cleaned is None:
        return default
    lowered = cleaned.lower()
    if lowered in {"true", "1", "yes", "y", "active"}:
        return True
    if lowered in {"false", "0", "no", "n", "inactive"}:
        return False
    return default
