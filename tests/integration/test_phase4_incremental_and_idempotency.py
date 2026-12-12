"""Integration tests for Phase 4 incremental loading, watermarks, backfills, and idempotency."""

from datetime import UTC, date, datetime
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.models.analytics import DimCustomer, FactSales
from app.models.operations import EtlWatermark
from backend.mock_source_api.app import app as mock_api_app
from etl.pipelines.runner import PipelineRunner


@pytest.mark.integration
def test_full_refresh_rerun_is_strictly_idempotent(db_session, test_session_factory) -> None:
    runner = PipelineRunner(session_factory=test_session_factory)
    runner.run_pipeline("customer_data_etl")
    runner.run_pipeline("product_data_etl")

    first = runner.run_pipeline("daily_sales_csv_etl", full_refresh=True)
    assert first.records_inserted == 90
    assert first.records_updated == 0

    second = runner.run_pipeline("daily_sales_csv_etl", full_refresh=True)
    assert second.records_inserted == 0
    assert second.records_updated == 0
    assert second.records_unchanged == 90

    facts = db_session.scalars(select(FactSales)).all()
    assert len(facts) == 90


@pytest.mark.integration
def test_incremental_csv_watermark_skips_unchanged_and_applies_delta(
    db_session, test_session_factory, tmp_path: Path
) -> None:
    runner = PipelineRunner(session_factory=test_session_factory)
    csv_path = tmp_path / "customers_inc.csv"
    csv_path.write_text(
        "customer_id,first_name,last_name,email,city,updated_at\n"
        "C-100,Maya,Lin,maya.lin@example.com,Seattle,2026-05-01T10:00:00Z\n"
        "C-101,Liam,Ng,liam.ng@example.com,Austin,2026-05-02T10:00:00Z\n",
        encoding="utf-8",
    )

    run1 = runner.run_pipeline("customer_data_etl", source_path_override=str(csv_path))
    assert run1.records_inserted == 2
    assert run1.records_updated == 0

    # Re-run unchanged file: skipped via file checksum watermark
    run2 = runner.run_pipeline("customer_data_etl", source_path_override=str(csv_path))
    assert run2.records_extracted == 0
    assert run2.records_inserted == 0
    assert run2.records_updated == 0

    # Append 1 brand new customer and update C-101 with newer updated_at
    csv_path.write_text(
        "customer_id,first_name,last_name,email,city,updated_at\n"
        "C-100,Maya,Lin,maya.lin@example.com,Seattle,2026-05-01T10:00:00Z\n"
        "C-101,Liam,Ng,liam.ng@example.com,Chicago,2026-05-10T10:00:00Z\n"
        "C-102,Noah,Kim,noah.kim@example.com,Denver,2026-05-11T10:00:00Z\n",
        encoding="utf-8",
    )

    run3 = runner.run_pipeline("customer_data_etl", source_path_override=str(csv_path))
    assert run3.records_extracted == 3
    assert run3.records_processed == 2  # only delta records past watermark 2026-05-02
    assert run3.records_inserted == 1
    assert run3.records_updated == 1

    db_session.expire_all()
    c101 = db_session.scalar(select(DimCustomer).where(DimCustomer.customer_id == "C-101"))
    assert c101 is not None and c101.city == "Chicago"


@pytest.mark.integration
def test_api_watermark_and_backfill_preserve_monotonic_cursor(db_session, test_session_factory) -> None:
    mock_http = TestClient(mock_api_app)
    runner = PipelineRunner(session_factory=test_session_factory, api_client=mock_http)

    runner.run_pipeline("customer_data_etl")
    runner.run_pipeline("product_data_etl")

    api_run1 = runner.run_pipeline("external_sales_api_etl", trigger_type="api")
    assert api_run1.records_extracted == 24
    assert api_run1.records_inserted == 24

    # Second run automatically sends updated_since watermark and receives 0 new rows
    api_run2 = runner.run_pipeline("external_sales_api_etl", trigger_type="api")
    assert api_run2.records_extracted == 0
    assert api_run2.records_inserted == 0

    # Run a historical backfill on orders CSV (Jan-Feb 2026 only) and check watermark stays monotonic
    runner.run_pipeline("daily_sales_csv_etl")  # sets CSV watermark to July 2026
    wm_before = db_session.scalar(
        select(EtlWatermark).where(
            EtlWatermark.entity_name == "orders",
            EtlWatermark.source_name == "orders.csv",
        )
    )
    assert wm_before is not None
    ts_before = wm_before.last_watermark_timestamp
    assert ts_before is not None

    backfill_run = runner.run_pipeline(
        "daily_sales_csv_etl",
        trigger_type="backfill",
        backfill_start_date=date(2026, 1, 1),
        backfill_end_date=date(2026, 2, 28),
    )
    assert backfill_run.records_processed > 0
    assert backfill_run.records_processed < 90  # filtered strictly to Jan-Feb window

    db_session.expire_all()
    wm_after = db_session.scalar(
        select(EtlWatermark).where(
            EtlWatermark.entity_name == "orders",
            EtlWatermark.source_name == "orders.csv",
        )
    )
    assert wm_after is not None
    assert wm_after.last_watermark_timestamp is not None
    # Normalize naive sqlite datetime to UTC for exact assertion
    after_utc = (
        wm_after.last_watermark_timestamp.replace(tzinfo=UTC)
        if wm_after.last_watermark_timestamp.tzinfo is None
        else wm_after.last_watermark_timestamp
    )
    before_utc = ts_before.replace(tzinfo=UTC) if ts_before.tzinfo is None else ts_before
    assert after_utc >= before_utc
    assert isinstance(after_utc, datetime)
