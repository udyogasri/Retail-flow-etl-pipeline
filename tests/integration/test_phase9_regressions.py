"""Regression tests for Phase 9 live audit fixes."""

from pathlib import Path

import httpx
import pytest

from etl.extract.api_extractor import RestApiExtractor
from etl.pipelines.runner import PipelineRunner


@pytest.mark.unit
def test_rest_api_extractor_preserves_endpoint_query_params() -> None:
    seen_queries: list[dict[str, str]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen_queries.append(dict(request.url.params))
        return httpx.Response(200, json={"items": [], "has_next": False})

    client = httpx.Client(base_url="http://mock.local", transport=httpx.MockTransport(handler))
    extractor = RestApiExtractor(
        base_url="http://mock.local",
        endpoint="/v1/orders?simulate_error=false&tenant=us",
        http_client=client,
    )
    extractor.extract(updated_since="2026-07-01T00:00:00Z")
    assert seen_queries[0]["simulate_error"] == "false"
    assert seen_queries[0]["tenant"] == "us"
    assert seen_queries[0]["updated_since"] == "2026-07-01T00:00:00Z"


@pytest.mark.integration
def test_all_records_rejected_marks_run_failed_not_success(db_session, test_session_factory, tmp_path: Path) -> None:
    bad_csv = tmp_path / "all_bad_customers.csv"
    bad_csv.write_text(
        "customer_id,first_name,last_name,email,updated_at\n"
        ",Missing,Id,ok@example.com,2026-09-01T00:00:00Z\n"
        "C-BAD,Bad,Email,not-an-email,2026-09-01T00:00:00Z\n",
        encoding="utf-8",
    )
    runner = PipelineRunner(session_factory=test_session_factory)
    summary = runner.run_pipeline("customer_data_etl", source_path_override=str(bad_csv))
    assert summary.status == "failed"
    assert summary.records_extracted == 2
    assert summary.records_processed == 0
    assert summary.records_rejected == 2
    assert summary.error_message is not None
