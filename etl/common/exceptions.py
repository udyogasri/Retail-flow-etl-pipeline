"""Structured exception hierarchy for the RetailFlow ETL engine."""


class EtlError(Exception):
    """Base exception for all ETL pipeline errors."""

    stage: str = "etl"

    def __init__(self, message: str, *, stage: str | None = None, retryable: bool = False) -> None:
        super().__init__(message)
        if stage:
            self.stage = stage
        self.retryable = retryable


class ExtractionError(EtlError):
    """Raised when reading from CSV, JSON, or external API fails."""

    stage = "extraction"


class UnsupportedFileFormatError(ExtractionError):
    """Raised when an uploaded or configured source file has an unsupported extension/structure."""


class ExternalApiError(ExtractionError):
    """Raised when HTTP extraction fails after retries."""

    def __init__(self, message: str, *, status_code: int | None = None, retryable: bool = True) -> None:
        super().__init__(message, stage="extraction", retryable=retryable)
        self.status_code = status_code


class TransformationError(EtlError):
    """Raised when batch-level transformation fails unexpectedly."""

    stage = "transformation"


class DataValidationError(EtlError):
    """Raised on fatal schema-level validation failure."""

    stage = "validation"


class LoadError(EtlError):
    """Raised when database loading or transaction commit fails."""

    stage = "load"

    def __init__(self, message: str, *, retryable: bool = True) -> None:
        super().__init__(message, stage="load", retryable=retryable)
