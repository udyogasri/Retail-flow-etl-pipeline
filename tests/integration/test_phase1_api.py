"""Integration tests for Phase 1 FastAPI foundation endpoints."""

import uuid

import pytest
from fastapi.testclient import TestClient

from app.models.operations import PipelineRun


@pytest.mark.integration
def test_health_endpoint_reports_connected_db(client: TestClient) -> None:
    response = client.get("/api/health")
    assert response.status_code == 200
    body = response.json()
    assert body["success"] is True
    assert body["data"]["status"] == "healthy"
    assert body["data"]["database"] == "connected"


@pytest.mark.integration
def test_pipeline_crud_pagination_filtering_and_validation(client: TestClient) -> None:
    # Seeded default pipelines should be listed with pagination metadata.
    list_resp = client.get("/api/pipelines?page=1&page_size=2&sort_by=name&sort_order=asc")
    assert list_resp.status_code == 200
    list_body = list_resp.json()
    assert list_body["success"] is True
    assert list_body["data"]["total"] == 5
    assert len(list_body["data"]["items"]) == 2
    assert list_body["data"]["total_pages"] == 3

    # Create a new pipeline.
    create_payload = {
        "name": "custom_orders_feed",
        "pipeline_type": "orders_csv",
        "description": "Custom regional sales CSV ingestion",
        "source_type": "csv",
        "source_path_or_url": "data/raw/regional_orders.csv",
        "schedule_cron": "0 4 * * *",
        "is_active": True,
        "retry_limit": 2,
        "retry_delay_seconds": 15,
        "incremental_column": "updated_at",
    }
    create_resp = client.post("/api/pipelines", json=create_payload)
    assert create_resp.status_code == 201
    created = create_resp.json()["data"]
    pipeline_id = created["id"]
    assert created["name"] == "custom_orders_feed"

    # Duplicate name returns standardized 409 conflict envelope.
    dup_resp = client.post("/api/pipelines", json=create_payload)
    assert dup_resp.status_code == 409
    assert dup_resp.json()["success"] is False
    assert dup_resp.json()["error"]["code"] == "CONFLICT"

    # Update pipeline configuration.
    update_resp = client.put(
        f"/api/pipelines/{pipeline_id}",
        json={"description": "Updated description", "retry_limit": 4, "is_active": False},
    )
    assert update_resp.status_code == 200
    assert update_resp.json()["data"]["retry_limit"] == 4
    assert update_resp.json()["data"]["is_active"] is False

    # Filter pipelines by is_active=false.
    filtered_resp = client.get("/api/pipelines?is_active=false")
    assert filtered_resp.status_code == 200
    assert filtered_resp.json()["data"]["total"] == 1
    assert filtered_resp.json()["data"]["items"][0]["id"] == pipeline_id

    # Invalid pipeline_type triggers standardized 422 error envelope.
    bad_resp = client.post(
        "/api/pipelines",
        json={"name": "bad_pipe", "pipeline_type": "invalid_type", "source_type": "csv"},
    )
    assert bad_resp.status_code == 422
    assert bad_resp.json()["success"] is False
    assert bad_resp.json()["error"]["code"] == "VALIDATION_ERROR"


@pytest.mark.integration
def test_runs_endpoints_return_seeded_run_history_and_404(client: TestClient, db_session) -> None:
    pipeline_id = uuid.UUID("11111111-1111-1111-1111-111111111103")
    run_id = uuid.uuid4()
    db_session.add(
        PipelineRun(
            run_id=run_id,
            pipeline_id=pipeline_id,
            trigger_type="manual",
            status="success",
            records_extracted=25,
            records_processed=24,
            records_rejected=1,
            records_inserted=20,
            records_updated=4,
        )
    )
    db_session.commit()

    runs_resp = client.get("/api/runs?status=success")
    assert runs_resp.status_code == 200
    assert runs_resp.json()["data"]["total"] == 1
    assert runs_resp.json()["data"]["items"][0]["run_id"] == str(run_id)
    assert runs_resp.json()["data"]["items"][0]["pipeline_name"] == "daily_sales_csv_etl"

    pipe_runs_resp = client.get(f"/api/pipelines/{pipeline_id}/runs")
    assert pipe_runs_resp.status_code == 200
    assert pipe_runs_resp.json()["data"]["total"] == 1

    single_resp = client.get(f"/api/runs/{run_id}")
    assert single_resp.status_code == 200
    assert single_resp.json()["data"]["records_rejected"] == 1

    missing_resp = client.get(f"/api/runs/{uuid.uuid4()}")
    assert missing_resp.status_code == 404
    assert missing_resp.json()["error"]["code"] == "NOT_FOUND"
