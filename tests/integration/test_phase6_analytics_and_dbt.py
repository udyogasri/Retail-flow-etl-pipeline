"""Tests for Phase 6 analytics REST endpoints and dbt project configuration."""

from pathlib import Path

import pytest
import yaml
from fastapi.testclient import TestClient

DBT_DIR = Path(__file__).resolve().parents[2] / "dbt"


@pytest.mark.integration
def test_analytics_endpoints_return_real_star_schema_metrics(client: TestClient) -> None:
    # Seed warehouse via real ETL API triggers
    for pid in (
        "11111111-1111-1111-1111-111111111101",
        "11111111-1111-1111-1111-111111111102",
        "11111111-1111-1111-1111-111111111103",
    ):
        resp = client.post(f"/api/pipelines/{pid}/run", json={"trigger_type": "manual"})
        assert resp.status_code == 202

    overview = client.get("/api/analytics/overview")
    assert overview.status_code == 200
    ov = overview.json()["data"]
    assert float(ov["total_revenue"]) > 0
    assert ov["total_orders"] > 0
    assert ov["total_customers"] == 30
    assert ov["total_products"] == 20
    assert ov["total_pipelines"] == 5
    assert ov["total_executions"] == 3
    assert ov["records_rejected"] == 4

    rev_monthly = client.get("/api/analytics/revenue?granularity=monthly")
    assert rev_monthly.status_code == 200
    rm = rev_monthly.json()["data"]
    assert rm["granularity"] == "monthly"
    assert len(rm["trend"]) >= 4
    assert len(rm["by_category"]) >= 4
    assert len(rm["by_channel"]) >= 2

    rev_daily = client.get("/api/analytics/revenue?granularity=daily&category=Electronics")
    assert rev_daily.status_code == 200
    assert rev_daily.json()["data"]["granularity"] == "daily"

    products = client.get("/api/analytics/products?page=1&page_size=5&sort_by=net_revenue")
    assert products.status_code == 200
    assert products.json()["data"]["total"] == 20
    assert len(products.json()["data"]["items"]) == 5

    customers = client.get("/api/analytics/customers?page=1&page_size=5&sort_by=lifetime_revenue")
    assert customers.status_code == 200
    assert customers.json()["data"]["total"] == 30
    assert len(customers.json()["data"]["items"]) == 5


@pytest.mark.unit
def test_dbt_models_tests_and_documentation_complete() -> None:
    project_cfg = yaml.safe_load((DBT_DIR / "dbt_project.yml").read_text(encoding="utf-8"))
    assert project_cfg["name"] == "retailflow"

    expected_models = {
        DBT_DIR / "models" / "staging" / "stg_sales.sql",
        DBT_DIR / "models" / "staging" / "stg_customers.sql",
        DBT_DIR / "models" / "staging" / "stg_products.sql",
        DBT_DIR / "models" / "marts" / "fct_sales.sql",
        DBT_DIR / "models" / "marts" / "dim_customers.sql",
        DBT_DIR / "models" / "marts" / "dim_products.sql",
        DBT_DIR / "models" / "marts" / "agg_daily_sales.sql",
        DBT_DIR / "models" / "marts" / "agg_monthly_sales.sql",
    }
    for path in expected_models:
        assert path.exists(), f"Missing dbt model: {path}"

    marts_schema = yaml.safe_load((DBT_DIR / "models" / "marts" / "schema.yml").read_text(encoding="utf-8"))
    marts_yaml_text = (DBT_DIR / "models" / "marts" / "schema.yml").read_text(encoding="utf-8")
    assert len(marts_schema["models"]) == 5
    for test_keyword in ("unique", "not_null", "relationships", "accepted_values"):
        assert test_keyword in marts_yaml_text

    assert (DBT_DIR / "tests" / "assert_positive_net_revenue.sql").exists()
    assert (DBT_DIR / "tests" / "assert_daily_monthly_revenue_reconcile.sql").exists()
