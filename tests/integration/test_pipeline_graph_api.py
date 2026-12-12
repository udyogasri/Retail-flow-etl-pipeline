"""Integration tests for GET /api/pipelines/{pipeline_id}/graph."""

import uuid

import pytest
from fastapi.testclient import TestClient

from app.models.operations import DataQualityResult, PipelineRun, PipelineRunLog, RejectedRecord


@pytest.mark.integration
def test_pipeline_graph_blueprint_when_no_runs_exist(client: TestClient) -> None:
    pipeline_id = "11111111-1111-1111-1111-111111111101"
    resp = client.get(f"/api/pipelines/{pipeline_id}/graph")
    assert resp.status_code == 200

    graph = resp.json()["data"]
    assert graph["pipeline_name"] == "customer_data_etl"
    assert graph["selected_run_id"] is None
    assert len(graph["nodes"]) == 6
    assert len(graph["edges"]) == 5
    assert all(node["status"] == "idle" for node in graph["nodes"])


@pytest.mark.integration
def test_pipeline_graph_single_entity_run_telemetry_and_quarantine(
    client: TestClient,
    db_session,
) -> None:
    pipeline_id = uuid.UUID("11111111-1111-1111-1111-111111111103")
    run_id = uuid.uuid4()
    db_session.add(
        PipelineRun(
            run_id=run_id,
            pipeline_id=pipeline_id,
            trigger_type="manual",
            status="partial_success",
            records_extracted=93,
            records_processed=90,
            records_rejected=2,
            records_inserted=90,
            records_updated=0,
        )
    )
    db_session.flush()
    db_session.add_all(
        [
            PipelineRunLog(
                run_id=run_id,
                task_name="extract_orders",
                severity="INFO",
                message="Extracted 93 orders rows from 'orders.csv'",
            ),
            PipelineRunLog(
                run_id=run_id,
                task_name="validate_orders",
                severity="WARNING",
                message="Quarantined 2 rejected orders records",
            ),
            PipelineRunLog(
                run_id=run_id,
                task_name="load_orders",
                severity="INFO",
                message="Loaded orders: staging(ins=91, upd=0), warehouse(ins=90, upd=0, unch=0)",
            ),
            DataQualityResult(
                run_id=run_id,
                entity_name="orders",
                check_name="positive_total_amount",
                check_type="pandera",
                status="warning",
                records_checked=93,
                records_failed=2,
            ),
            RejectedRecord(
                run_id=run_id,
                entity_name="orders",
                source_name="orders.csv",
                rejection_stage="validation",
                rejection_reason="negative amount",
                raw_payload={"order_id": "ORD-BAD-1"},
            ),
            RejectedRecord(
                run_id=run_id,
                entity_name="orders",
                source_name="orders.csv",
                rejection_stage="referential",
                rejection_reason="missing product",
                raw_payload={"order_id": "ORD-BAD-2"},
            ),
        ]
    )
    db_session.commit()

    resp = client.get(f"/api/pipelines/{pipeline_id}/graph?run_id={run_id}")
    assert resp.status_code == 200
    graph = resp.json()["data"]
    assert graph["selected_run_id"] == str(run_id)
    nodes = {n["id"]: n for n in graph["nodes"]}

    assert nodes["extract"]["status"] == "success"
    assert nodes["extract"]["records_in"] == 93
    assert nodes["validate"]["status"] == "warning"
    assert nodes["validate"]["records_rejected"] == 2
    assert nodes["quarantine"]["status"] == "warning"
    assert nodes["quarantine"]["records_rejected"] == 2
    assert nodes["warehouse_load"]["status"] == "success"
    assert nodes["warehouse_load"]["details"]["warehouse_inserted"] == 90

    # Asking for a run_id that belongs to another pipeline should return 404.
    other_pipeline_id = "11111111-1111-1111-1111-111111111101"
    mismatch_resp = client.get(f"/api/pipelines/{other_pipeline_id}/graph?run_id={run_id}")
    assert mismatch_resp.status_code == 404


@pytest.mark.integration
def test_pipeline_graph_composite_e2e_topology(client: TestClient, db_session) -> None:
    pipeline_id = uuid.UUID("11111111-1111-1111-1111-111111111105")
    run_id = uuid.uuid4()
    db_session.add(
        PipelineRun(
            run_id=run_id,
            pipeline_id=pipeline_id,
            trigger_type="manual",
            status="success",
            records_extracted=0,
            records_processed=0,
            records_rejected=0,
            records_inserted=0,
            records_updated=0,
        )
    )
    db_session.flush()
    db_session.add_all(
        [
            PipelineRunLog(
                run_id=run_id,
                task_name="extract_customers",
                severity="INFO",
                message="Incremental skip for customers: 'customers.csv' checksum unchanged since last watermark.",
            ),
            PipelineRunLog(
                run_id=run_id,
                task_name="extract_products",
                severity="INFO",
                message="Incremental skip for products: 'products.csv' checksum unchanged since last watermark.",
            ),
            PipelineRunLog(
                run_id=run_id,
                task_name="extract_orders",
                severity="INFO",
                message="Incremental skip for orders: 'orders.csv' checksum unchanged since last watermark.",
            ),
            PipelineRunLog(
                run_id=run_id,
                task_name="extract_orders",
                severity="INFO",
                message="Extracted 0 orders rows from 'http://127.0.0.1:8001/v1/orders'",
            ),
        ]
    )
    db_session.commit()

    resp = client.get(f"/api/pipelines/{pipeline_id}/graph")
    assert resp.status_code == 200
    graph = resp.json()["data"]
    assert graph["pipeline_type"] == "full_e2e"
    assert len(graph["nodes"]) == 10
    assert len(graph["edges"]) == 11
    nodes = {n["id"]: n for n in graph["nodes"]}
    assert nodes["cust_extract"]["status"] == "skipped"
    assert nodes["prod_extract"]["status"] == "skipped"
    assert nodes["orders_csv_extract"]["status"] == "skipped"
    assert nodes["dbt_marts"]["stage_type"] == "dbt"
