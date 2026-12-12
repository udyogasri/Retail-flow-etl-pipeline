"""CSV source extractor with extension validation and raw string preservation."""

import uuid
from pathlib import Path
from typing import Any

import pandas as pd

from etl.common.exceptions import ExtractionError, UnsupportedFileFormatError
from etl.common.hashing import compute_file_checksum, compute_record_hash
from etl.extract.base import BaseExtractor, ExtractedBatch, ExtractedRecord


class CsvExtractor(BaseExtractor):
    """Extracts rows from a local CSV file while preserving original values."""

    source_type = "csv"

    def __init__(self, file_path: str | Path, *, source_id: uuid.UUID | None = None) -> None:
        self.file_path = Path(file_path)
        self.source_id = source_id

    def extract(self, **kwargs: Any) -> ExtractedBatch:
        if not self.file_path.exists():
            raise ExtractionError(f"CSV source file not found: {self.file_path}")
        if self.file_path.suffix.lower() != ".csv":
            raise UnsupportedFileFormatError(
                f"Expected '.csv' file extension, got '{self.file_path.suffix}' for {self.file_path.name}"
            )

        try:
            df = pd.read_csv(self.file_path, dtype=str, keep_default_na=False)
        except Exception as exc:
            raise ExtractionError(f"Failed to read CSV file '{self.file_path.name}': {exc}") from exc

        if df.empty and len(df.columns) == 0:
            raise ExtractionError(f"CSV file '{self.file_path.name}' contains no columns or headers.")

        records: list[ExtractedRecord] = []
        raw_dicts = df.to_dict(orient="records")
        for idx, row in enumerate(raw_dicts, start=1):
            clean_row = {str(k): ("" if v is None else str(v)) for k, v in row.items()}
            if all(val.strip() == "" for val in clean_row.values()):
                continue
            records.append(
                ExtractedRecord(
                    row_number=idx,
                    raw_payload=clean_row,
                    record_hash=compute_record_hash(clean_row),
                )
            )

        return ExtractedBatch(
            source_name=self.file_path.name,
            source_type=self.source_type,
            records=records,
            file_checksum=compute_file_checksum(self.file_path),
            source_id=self.source_id,
        )
