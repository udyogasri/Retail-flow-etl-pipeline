"""JSON source extractor supporting arrays, wrapper envelopes, and NDJSON."""

import json
import uuid
from pathlib import Path
from typing import Any

from etl.common.exceptions import ExtractionError, UnsupportedFileFormatError
from etl.common.hashing import compute_file_checksum, compute_record_hash
from etl.extract.base import BaseExtractor, ExtractedBatch, ExtractedRecord


class JsonExtractor(BaseExtractor):
    """Extracts records from JSON or newline-delimited JSON files."""

    source_type = "json"

    def __init__(self, file_path: str | Path, *, source_id: uuid.UUID | None = None) -> None:
        self.file_path = Path(file_path)
        self.source_id = source_id

    def extract(self, **kwargs: Any) -> ExtractedBatch:
        if not self.file_path.exists():
            raise ExtractionError(f"JSON source file not found: {self.file_path}")
        if self.file_path.suffix.lower() not in {".json", ".ndjson"}:
            raise UnsupportedFileFormatError(f"Expected '.json' or '.ndjson' extension, got '{self.file_path.suffix}'")

        raw_text = self.file_path.read_text(encoding="utf-8").strip()
        if not raw_text:
            raise ExtractionError(f"JSON file '{self.file_path.name}' is empty.")

        items = self._parse_payload(raw_text)
        records: list[ExtractedRecord] = []
        for idx, item in enumerate(items, start=1):
            if not isinstance(item, dict):
                raise ExtractionError(
                    f"Invalid JSON record at index {idx}: expected object, got {type(item).__name__}."
                )
            normalized_dict = {str(k): v for k, v in item.items()}
            records.append(
                ExtractedRecord(
                    row_number=idx,
                    raw_payload=normalized_dict,
                    record_hash=compute_record_hash(normalized_dict),
                )
            )

        return ExtractedBatch(
            source_name=self.file_path.name,
            source_type=self.source_type,
            records=records,
            file_checksum=compute_file_checksum(self.file_path),
            source_id=self.source_id,
        )

    def _parse_payload(self, raw_text: str) -> list[Any]:
        try:
            parsed = json.loads(raw_text)
        except json.JSONDecodeError as exc:
            # Attempt NDJSON parsing if multiline
            lines = [line.strip() for line in raw_text.splitlines() if line.strip()]
            if len(lines) > 1:
                try:
                    return [json.loads(line) for line in lines]
                except json.JSONDecodeError as ndjson_exc:
                    raise ExtractionError(
                        f"Malformed JSON content in '{self.file_path.name}': {ndjson_exc}"
                    ) from ndjson_exc
            raise ExtractionError(f"Malformed JSON content in '{self.file_path.name}': {exc}") from exc

        if isinstance(parsed, list):
            return parsed
        if isinstance(parsed, dict):
            for key in ("records", "items", "data", "orders"):
                if isinstance(parsed.get(key), list):
                    return parsed[key]
            return [parsed]
        raise ExtractionError(
            f"Unsupported top-level JSON structure in '{self.file_path.name}': {type(parsed).__name__}"
        )
