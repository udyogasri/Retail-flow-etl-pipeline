"""Reusable retry utilities with exponential backoff for transient ETL errors."""

import logging
import time
from collections.abc import Callable

logger = logging.getLogger(__name__)


def retry_operation[T](
    fn: Callable[[], T],
    *,
    max_attempts: int = 3,
    base_delay_seconds: float = 0.5,
    retryable_exceptions: tuple[type[BaseException], ...] = (Exception,),
    on_retry: Callable[[int, BaseException], None] | None = None,
) -> T:
    """Execute fn up to max_attempts times with exponential backoff on retryable errors."""
    last_error: BaseException | None = None
    attempts = max(1, max_attempts)
    for attempt in range(1, attempts + 1):
        try:
            return fn()
        except retryable_exceptions as exc:
            last_error = exc
            if attempt >= attempts:
                raise
            if on_retry is not None:
                on_retry(attempt, exc)
            delay = base_delay_seconds * (2 ** (attempt - 1))
            logger.warning(
                "Attempt %d/%d failed (%s); retrying in %.2fs",
                attempt,
                attempts,
                exc,
                delay,
            )
            if delay > 0:
                time.sleep(delay)

    assert last_error is not None
    raise last_error
