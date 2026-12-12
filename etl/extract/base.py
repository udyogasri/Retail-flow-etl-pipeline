"""Base extraction models and abstract interface."""

import uuid
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any


@dataclass(slots=True)
class ExtractedRecord:
    """Single untouched source row with lineage hash and position."""

    row_number: int
    raw_payload: dict[str, Any]
    record_hash: str


@dataclass(slots=True)
class ExtractedBatch:
    """Collection of raw records produced by an extractor."""

    source_name: str
    source_type: str
    records: list[ExtractedRecord]
    file_checksum: str | None = None
    source_id: uuid.UUID | None = None
    extracted_at: datetime = field(default_factory=lambda: datetime.now(UTC))


class BaseExtractor(ABC):
    """Contract implemented by CSV, JSON, and REST API extractors."""

    source_type: str

    @abstractmethod
    def extract(self, **kwargs: Any) -> ExtractedBatch:
        """Extract raw records from the configured source."""
