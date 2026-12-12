"""REST API extractor with pagination, watermark filtering, and retry backoff."""

import time
from typing import Any
from urllib.parse import parse_qsl, urlsplit

import httpx

from etl.common.exceptions import ExternalApiError
from etl.common.hashing import compute_record_hash
from etl.extract.base import BaseExtractor, ExtractedBatch, ExtractedRecord


class RestApiExtractor(BaseExtractor):
    """Extracts paginated JSON payloads from an external REST endpoint."""

    source_type = "api"

    def __init__(
        self,
        base_url: str,
        endpoint: str = "/v1/orders",
        *,
        timeout: float = 10.0,
        max_retries: int = 3,
        retry_backoff_seconds: float = 0.5,
        page_size: int = 50,
        http_client: httpx.Client | None = None,
    ) -> None:
        parsed = urlsplit(endpoint if endpoint.startswith("/") else f"/{endpoint}")
        self.base_url = base_url.rstrip("/")
        self.endpoint = parsed.path or "/"
        self.endpoint_params = dict(parse_qsl(parsed.query))
        self.timeout = timeout
        self.max_retries = max_retries
        self.retry_backoff_seconds = retry_backoff_seconds
        self.page_size = page_size
        self._external_client = http_client

    def extract(
        self,
        *,
        updated_since: str | None = None,
        extra_params: dict[str, Any] | None = None,
        **kwargs: Any,
    ) -> ExtractedBatch:
        records: list[ExtractedRecord] = []
        page = 1
        row_counter = 0

        client = self._external_client or httpx.Client(base_url=self.base_url, timeout=self.timeout)
        owns_client = self._external_client is None
        try:
            while True:
                params: dict[str, Any] = {
                    **self.endpoint_params,
                    "page": page,
                    "page_size": self.page_size,
                }
                if updated_since:
                    params["updated_since"] = updated_since
                if extra_params:
                    params.update(extra_params)

                payload = self._fetch_page_with_retry(client, params)
                items = payload.get("items", [])
                if not isinstance(items, list):
                    raise ExternalApiError("External API response 'items' must be a list.")

                for item in items:
                    row_counter += 1
                    row_dict = {str(k): v for k, v in item.items()}
                    records.append(
                        ExtractedRecord(
                            row_number=row_counter,
                            raw_payload=row_dict,
                            record_hash=compute_record_hash(row_dict),
                        )
                    )

                if not payload.get("has_next") or not items:
                    break
                page += 1
        finally:
            if owns_client:
                client.close()

        query_suffix = (
            f"?{'&'.join(f'{k}={v}' for k, v in self.endpoint_params.items())}" if self.endpoint_params else ""
        )
        return ExtractedBatch(
            source_name=f"{self.base_url}{self.endpoint}{query_suffix}",
            source_type=self.source_type,
            records=records,
            file_checksum=None,
            source_id=None,
        )

    def _fetch_page_with_retry(self, client: httpx.Client, params: dict[str, Any]) -> dict[str, Any]:
        last_exc: Exception | None = None
        for attempt in range(1, self.max_retries + 2):
            try:
                response = client.get(self.endpoint, params=params)
                if response.status_code >= 500:
                    raise ExternalApiError(
                        f"Upstream API returned HTTP {response.status_code}",
                        status_code=response.status_code,
                        retryable=True,
                    )
                if response.status_code >= 400:
                    raise ExternalApiError(
                        f"Upstream API rejected request with HTTP {response.status_code}: {response.text}",
                        status_code=response.status_code,
                        retryable=False,
                    )
                data = response.json()
                if not isinstance(data, dict):
                    raise ExternalApiError("Expected JSON object from external API.", retryable=False)
                return data
            except ExternalApiError as exc:
                last_exc = exc
                if not exc.retryable or attempt > self.max_retries:
                    raise
            except (httpx.RequestError, ValueError) as exc:
                last_exc = ExternalApiError(
                    f"Request failed contacting {self.base_url}{self.endpoint}: {exc}",
                    retryable=True,
                )
                if attempt > self.max_retries:
                    raise last_exc from exc

            sleep_for = self.retry_backoff_seconds * (2 ** (attempt - 1))
            if sleep_for > 0:
                time.sleep(sleep_for)

        raise ExternalApiError(f"Failed fetching external API after retries: {last_exc}")
