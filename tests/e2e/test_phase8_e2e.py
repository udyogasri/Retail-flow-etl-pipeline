"""End-to-end workflow tests spanning file upload, full_e2e ETL, warehouse, and analytics APIs."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.core.config import get_settings
from app.models.analytics import FactSales
from backend.mock_source_api.app import app as mock_api_app
from etl.pipelines.runner import PipelineRunner


@pytest.mark.e2e
def test_complete_e2e_pipeline_upload_json_and_analytics_reconciliation(
    client: TestClient,
    db_session,
    test_session_factory,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    settings = get_settings()
    monkeypatch.setattr(settings, "data_dir", tmp_path)

    # 1. Run complete_e2e_etl (customers CSV + products CSV + orders CSV + mock REST API)
    runner = PipelineRunner(session_factory=test_session_factory, api_client=TestClient(mock_api_app))
    e2e_summary = runner.run_pipeline("complete_e2e_etl", trigger_type="manual")

    assert e2e_summary.status == "partial_success"
    # 30 customers + 20 products + 90 CSV orders + 24 API orders = 164 inserted warehouse records
    assert e2e_summary.records_inserted == 164
    assert e2e_summary.records_rejected == 4

    # 2. Re-run complete_e2e_etl incrementally: unchanged files & API watermark yield 0 updates
    rerun_summary = runner.run_pipeline("complete_e2e_etl", trigger_type="manual")
    assert rerun_summary.records_inserted == 0
    assert rerun_summary.records_updated == 0

    # 3. Upload extra JSON orders file via REST API and ingest it into daily_sales_csv_etl
    json_sample = Path("data/sample/orders_extra.json").read_bytes()
    up_resp = client.post(
        "/api/data/upload",
        data={"entity_type": "orders"},
        files={"file": ("orders_extra.json", json_sample, "application/json")},
    )
    assert up_resp.status_code == 201
    source_id = up_resp.json()["data"]["id"]

    ord_pipe_id = "11111111-1111-1111-1111-111111111103"
    trig_resp = client.post(
        f"/api/pipelines/{ord_pipe_id}/run",
        json={"source_id": source_id, "trigger_type": "manual"},
    )
    assert trig_resp.status_code == 202

    # 4. Verify total facts = 90 CSV + 24 API + 12 JSON = 126 rows in star schema
    db_session.expire_all()
    facts = db_session.scalars(select(FactSales)).all()
    assert len(facts) == 126

    # 5. Verify Analytics overview reconciles with star schema facts
    overview = client.get("/api/analytics/overview").json()["data"]
    assert overview["total_customers"] == 30
    assert overview["total_products"] == 20
    assert overview["total_executions"] == 3
    assert overview["total_orders"] > 90
    assert float(overview["total_revenue"]) > 0
