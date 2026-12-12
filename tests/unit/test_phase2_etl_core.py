"""Unit tests for Phase 2 extractors, transformers, and schema parity."""

import json
from decimal import Decimal
from pathlib import Path

import httpx
import pytest

from app.models import Base
from etl.common.exceptions import ExternalApiError, ExtractionError, UnsupportedFileFormatError
from etl.common.tables import etl_metadata
from etl.extract.api_extractor import RestApiExtractor
from etl.extract.csv_extractor import CsvExtractor
from etl.extract.json_extractor import JsonExtractor
from etl.transform.customers_transformer import transform_customers
from etl.transform.orders_transformer import transform_orders
from etl.transform.products_transformer import transform_products


@pytest.mark.unit
def test_etl_core_tables_match_orm_metadata_columns() -> None:
    assert set(etl_metadata.tables.keys()) == set(Base.metadata.tables.keys())
    for table_name, orm_table in Base.metadata.tables.items():
        etl_cols = {c.name for c in etl_metadata.tables[table_name].columns}
        orm_cols = {c.name for c in orm_table.columns}
        assert etl_cols == orm_cols, f"Column mismatch on {table_name}"


@pytest.mark.unit
def test_csv_extractor_validation_and_extraction(tmp_path: Path) -> None:
    bad_ext = tmp_path / "orders.txt"
    bad_ext.write_text("a,b\n1,2\n", encoding="utf-8")
    with pytest.raises(UnsupportedFileFormatError):
        CsvExtractor(bad_ext).extract()

    with pytest.raises(ExtractionError):
        CsvExtractor(tmp_path / "missing.csv").extract()

    csv_file = tmp_path / "sample.csv"
    csv_file.write_text(
        "order_id,amount\nORD-1,0012.50\n,\nORD-2,45.00\n",
        encoding="utf-8",
    )
    batch = CsvExtractor(csv_file).extract()
    assert batch.source_type == "csv"
    assert len(batch.records) == 2
    assert batch.records[0].raw_payload["amount"] == "0012.50"
    assert batch.file_checksum is not None


@pytest.mark.unit
def test_json_extractor_variants(tmp_path: Path) -> None:
    envelope_file = tmp_path / "orders.json"
    envelope_file.write_text(
        json.dumps({"records": [{"OrderID": "ORD-10", "Qty": 2}]}),
        encoding="utf-8",
    )
    batch = JsonExtractor(envelope_file).extract()
    assert len(batch.records) == 1
    assert batch.records[0].raw_payload["OrderID"] == "ORD-10"

    ndjson_file = tmp_path / "events.ndjson"
    ndjson_file.write_text('{"id": 1}\n{"id": 2}\n', encoding="utf-8")
    ndjson_batch = JsonExtractor(ndjson_file).extract()
    assert len(ndjson_batch.records) == 2

    bad_file = tmp_path / "broken.json"
    bad_file.write_text("{not valid json", encoding="utf-8")
    with pytest.raises(ExtractionError):
        JsonExtractor(bad_file).extract()


@pytest.mark.unit
def test_rest_api_extractor_pagination_and_retries() -> None:
    calls = {"count": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        calls["count"] += 1
        page = int(request.url.params.get("page", "1"))
        if calls["count"] == 1:
            return httpx.Response(503, json={"detail": "Temporary outage"})
        if page == 1:
            assert request.url.params.get("updated_since") == "2026-07-01T00:00:00Z"
            return httpx.Response(
                200,
                json={"items": [{"order_id": "O1"}], "has_next": True},
            )
        return httpx.Response(200, json={"items": [{"order_id": "O2"}], "has_next": False})

    client = httpx.Client(base_url="http://mock.local", transport=httpx.MockTransport(handler))
    extractor = RestApiExtractor(
        base_url="http://mock.local",
        endpoint="/v1/orders",
        max_retries=2,
        retry_backoff_seconds=0.0,
        http_client=client,
    )
    batch = extractor.extract(updated_since="2026-07-01T00:00:00Z")
    assert calls["count"] == 3
    assert [r.raw_payload["order_id"] for r in batch.records] == ["O1", "O2"]

    def bad_request_handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(400, text="Bad query")

    bad_client = httpx.Client(base_url="http://mock.local", transport=httpx.MockTransport(bad_request_handler))
    with pytest.raises(ExternalApiError):
        RestApiExtractor(
            base_url="http://mock.local",
            retry_backoff_seconds=0.0,
            http_client=bad_client,
        ).extract()


@pytest.mark.unit
def test_customer_product_and_order_transformers_clean_dedupe_and_reject(tmp_path: Path) -> None:
    cust_csv = tmp_path / "customers.csv"
    cust_csv.write_text(
        "Cust_ID,FirstName,LastName,E-mail,updated_at\n"
        "C1,  alice , SMITH ,ALICE@EXAMPLE.COM,2026-01-01T00:00:00Z\n"
        "C1,Alice,Smith-New,alice.new@example.com,2026-02-01T00:00:00Z\n"
        "C2,Bob,Jones,bad-email,2026-01-01T00:00:00Z\n",
        encoding="utf-8",
    )
    c_res = transform_customers(CsvExtractor(cust_csv).extract())
    assert c_res.duplicates_removed == 1
    assert len(c_res.valid_records) == 1
    assert c_res.valid_records[0]["full_name"] == "Alice Smith-New"
    assert c_res.valid_records[0]["email"] == "alice.new@example.com"
    assert len(c_res.rejected_records) == 1
    assert "Invalid email" in c_res.rejected_records[0].rejection_reason

    prod_csv = tmp_path / "products.csv"
    prod_csv.write_text(
        "SKU,Title,Dept,Price,Cost\nP1,Laptop,Electronics,999.99,600.00\nP2,Broken,Electronics,-10.00,5.00\n",
        encoding="utf-8",
    )
    p_res = transform_products(CsvExtractor(prod_csv).extract())
    assert len(p_res.valid_records) == 1
    assert p_res.valid_records[0]["unit_price"] == Decimal("999.99")
    assert len(p_res.rejected_records) == 1

    orders_json = tmp_path / "orders.json"
    orders_json.write_text(
        json.dumps(
            [
                {
                    "OrderID": "ORD-1",
                    "Cust_ID": "C1",
                    "SKU": "P1",
                    "OrderDate": "05/14/2026 12:30:00",
                    "Qty": 2,
                    "UnitPrice": 50.0,
                    "Status": "completed",
                },
                {
                    "OrderID": "ORD-2",
                    "Cust_ID": "C1",
                    "SKU": "P1",
                    "OrderDate": "2026-05-15",
                    "Qty": -1,
                    "UnitPrice": 50.0,
                    "TotalAmount": -50.0,
                },
            ]
        ),
        encoding="utf-8",
    )
    o_res = transform_orders(JsonExtractor(orders_json).extract())
    assert len(o_res.valid_records) == 1
    assert o_res.valid_records[0]["total_amount"] == Decimal("100.00")
    assert str(o_res.valid_records[0]["order_date"]) == "2026-05-14"
    assert len(o_res.rejected_records) == 1
