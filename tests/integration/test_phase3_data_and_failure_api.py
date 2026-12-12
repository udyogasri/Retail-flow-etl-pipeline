"""Integration tests for Phase 3 upload, data quality, logs, failure handling, and retries."""

import uuid
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.models.operations import PipelineRun


@pytest.mark.integration
def test_file_upload_validation_and_source_processing(
    client: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    settings = get_settings()
    monkeypatch.setattr(settings, "data_dir", tmp_path)

    # Reject unsupported file extension
    bad_resp = client.post(
        "/api/data/upload",
        data={"entity_type": "customers"},
        files={"file": ("malware.exe", b"binary", "application/octet-stream")},
    )
    assert bad_resp.status_code == 400
    assert bad_resp.json()["error"]["code"] == "BAD_REQUEST"

    # Reject empty file
    empty_resp = client.post(
        "/api/data/upload",
        data={"entity_type": "customers"},
        files={"file": ("empty.csv", b"", "text/csv")},
    )
    assert empty_resp.status_code == 400

    # Valid CSV upload
    csv_bytes = (
        b"customer_id,first_name,last_name,email,country,updated_at\n"
        b"CUST-UP-1,  nina , PATEL ,NINA.PATEL@EXAMPLE.COM,India,2026-08-01T10:00:00Z\n"
        b"CUST-UP-BAD,Bad,User,invalid-email,USA,2026-08-01T10:00:00Z\n"
    )
    up_resp = client.post(
        "/api/data/upload",
        data={"entity_type": "customers"},
        files={"file": ("new_customers.csv", csv_bytes, "text/csv")},
    )
    assert up_resp.status_code == 201
    source_data = up_resp.json()["data"]
    source_id = source_data["id"]
    assert source_data["row_count_detected"] == 2
    assert source_data["processing_status"] == "uploaded"

    # Trigger customer pipeline against uploaded source_id
    run_resp = client.post(
        "/api/pipelines/11111111-1111-1111-1111-111111111101/run",
        json={"source_id": source_id, "trigger_type": "manual"},
    )
    assert run_resp.status_code == 202
    run_id = run_resp.json()["data"]["run_id"]

    # Source status updated to processed
    sources_resp = client.get("/api/data/sources?entity_type=customers")
    assert sources_resp.status_code == 200
    assert sources_resp.json()["data"]["items"][0]["processing_status"] == "processed"

    # Check rejected records, quality results, summary, and logs endpoints
    rej_resp = client.get(f"/api/data/rejected-records?run_id={run_id}")
    assert rej_resp.status_code == 200
    assert rej_resp.json()["data"]["total"] == 1
    assert "Invalid email" in rej_resp.json()["data"]["items"][0]["rejection_reason"]

    dq_resp = client.get(f"/api/data/quality-results?run_id={run_id}")
    assert dq_resp.status_code == 200
    assert dq_resp.json()["data"]["total"] >= 2

    summary_resp = client.get("/api/data/quality-summary")
    assert summary_resp.status_code == 200
    assert summary_resp.json()["data"]["total_rejected_records"] == 1

    logs_resp = client.get(f"/api/runs/{run_id}/logs?severity=WARNING")
    assert logs_resp.status_code == 200
    assert logs_resp.json()["data"]["total"] >= 1


@pytest.mark.integration
def test_pipeline_failure_logging_and_retry_workflow(client: TestClient, db_session, tmp_path: Path) -> None:
    cust_pipe_id = "11111111-1111-1111-1111-111111111101"
    missing_file = tmp_path / "does_not_exist.csv"

    # Trigger pipeline pointing to a missing file; TestClient executes BackgroundTask and catches inside worker
    resp = client.post(
        f"/api/pipelines/{cust_pipe_id}/run",
        json={"source_path": str(missing_file), "trigger_type": "manual"},
    )
    assert resp.status_code == 202
    failed_run_id = uuid.UUID(resp.json()["data"]["run_id"])

    db_session.expire_all()
    failed_run = db_session.get(PipelineRun, failed_run_id)
    assert failed_run is not None
    assert failed_run.status == "failed"
    assert failed_run.error_message is not None
    assert failed_run.error_traceback is not None

    # Verify ERROR log with stack trace is queryable via both /runs/{id}/logs and /logs
    err_logs = client.get(f"/api/runs/{failed_run_id}/logs?severity=ERROR")
    assert err_logs.status_code == 200
    assert err_logs.json()["data"]["total"] == 1
    assert err_logs.json()["data"]["items"][0]["stack_trace"] is not None

    global_logs = client.get("/api/logs?search=failed")
    assert global_logs.status_code == 200
    assert global_logs.json()["data"]["total"] >= 1

    # Now create the missing file and retry the failed run
    missing_file.write_text(
        "customer_id,first_name,last_name,email,updated_at\n"
        "CUST-RETRY-1,Retry,Success,retry@example.com,2026-09-01T00:00:00Z\n",
        encoding="utf-8",
    )
    retry_resp = client.post(f"/api/runs/{failed_run_id}/retry")
    assert retry_resp.status_code == 202
    retry_run_id = uuid.UUID(retry_resp.json()["data"]["run_id"])

    db_session.expire_all()
    retry_run = db_session.get(PipelineRun, retry_run_id)
    assert retry_run is not None
    assert retry_run.parent_run_id == failed_run_id
    assert retry_run.attempt_number == 2
    assert retry_run.trigger_type == "retry"
    assert retry_run.status == "success"
    assert retry_run.records_inserted == 1
