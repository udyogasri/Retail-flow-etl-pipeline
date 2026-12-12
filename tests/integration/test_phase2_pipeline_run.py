"""Integration tests for Phase 2 ETL pipeline execution and API triggering."""

import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.models.analytics import DimCustomer, DimProduct, FactSales
from app.models.operations import DataQualityResult, PipelineRun, PipelineRunLog, RejectedRecord
from app.models.raw import RawCustomer, RawOrder, RawProduct
from app.models.staging import StgCustomer, StgOrder, StgProduct
from backend.mock_source_api.app import app as mock_api_app
from etl.pipelines.runner import PipelineRunner


@pytest.mark.integration
def test_api_triggered_pipelines_populate_raw_staging_analytics_and_rejections(client: TestClient, db_session) -> None:
    # 1. Trigger customer pipeline via REST API (BackgroundTasks runs in TestClient)
    cust_pipe_id = "11111111-1111-1111-1111-111111111101"
    resp_c = client.post(f"/api/pipelines/{cust_pipe_id}/run", json={"trigger_type": "manual"})
    assert resp_c.status_code == 202
    c_run_id = uuid.UUID(resp_c.json()["data"]["run_id"])

    # 2. Trigger product pipeline via REST API
    prod_pipe_id = "11111111-1111-1111-1111-111111111102"
    resp_p = client.post(f"/api/pipelines/{prod_pipe_id}/run", json={"trigger_type": "manual"})
    assert resp_p.status_code == 202

    # 3. Trigger daily sales CSV pipeline via REST API
    ord_pipe_id = "11111111-1111-1111-1111-111111111103"
    resp_o = client.post(f"/api/pipelines/{ord_pipe_id}/run", json={"trigger_type": "manual"})
    assert resp_o.status_code == 202
    o_run_id = uuid.UUID(resp_o.json()["data"]["run_id"])

    db_session.expire_all()

    c_run = db_session.get(PipelineRun, c_run_id)
    assert c_run is not None
    assert c_run.status == "partial_success"
    assert c_run.records_extracted == 32
    assert c_run.records_rejected == 1
    assert c_run.records_inserted == 30

    o_run = db_session.get(PipelineRun, o_run_id)
    assert o_run is not None
    assert o_run.status == "partial_success"
    assert o_run.records_extracted == 93
    # 1 negative amount + 1 unknown product reference quarantined
    assert o_run.records_rejected == 2
    assert o_run.records_inserted == 90

    assert len(db_session.scalars(select(RawCustomer)).all()) == 32
    assert len(db_session.scalars(select(StgCustomer)).all()) == 30
    assert len(db_session.scalars(select(DimCustomer)).all()) == 30

    assert len(db_session.scalars(select(RawProduct)).all()) == 21
    assert len(db_session.scalars(select(StgProduct)).all()) == 20
    assert len(db_session.scalars(select(DimProduct)).all()) == 20

    assert len(db_session.scalars(select(RawOrder)).all()) == 93
    assert len(db_session.scalars(select(StgOrder)).all()) == 91
    assert len(db_session.scalars(select(FactSales)).all()) == 90

    rejected = db_session.scalars(select(RejectedRecord)).all()
    assert len(rejected) == 4  # 1 customer + 1 product + 2 orders
    assert any("PROD-MISSING-777" in r.rejection_reason for r in rejected)

    dq_rows = db_session.scalars(select(DataQualityResult)).all()
    assert len(dq_rows) >= 4
    logs = db_session.scalars(select(PipelineRunLog)).all()
    assert len(logs) >= 6


@pytest.mark.integration
def test_external_sales_api_pipeline_runs_against_mock_source_api(db_session, test_session_factory) -> None:
    mock_http = TestClient(mock_api_app)
    runner = PipelineRunner(session_factory=test_session_factory, api_client=mock_http)
    runner.run_pipeline("customer_data_etl")
    runner.run_pipeline("product_data_etl")
    api_summary = runner.run_pipeline("external_sales_api_etl", trigger_type="api")

    assert api_summary.status == "success"
    assert api_summary.records_extracted == 24
    assert api_summary.records_inserted == 24
    assert api_summary.records_rejected == 0
