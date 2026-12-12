"""Pandera DataFrame contracts for cleaned staging entities."""

import pandera.pandas as pa

from etl.transform.utils import ALLOWED_ORDER_STATUSES

CUSTOMER_PANDERA_SCHEMA = pa.DataFrameSchema(
    columns={
        "customer_id": pa.Column(str, nullable=False, unique=True, checks=pa.Check.str_length(min_value=1)),
        "full_name": pa.Column(str, nullable=False, checks=pa.Check.str_length(min_value=1)),
        "email": pa.Column(
            str,
            nullable=False,
            checks=pa.Check.str_matches(r"^[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}$"),
        ),
        "country": pa.Column(str, nullable=False),
    },
    coerce=False,
)

PRODUCT_PANDERA_SCHEMA = pa.DataFrameSchema(
    columns={
        "product_id": pa.Column(str, nullable=False, unique=True, checks=pa.Check.str_length(min_value=1)),
        "product_name": pa.Column(str, nullable=False, checks=pa.Check.str_length(min_value=1)),
        "category": pa.Column(str, nullable=False, checks=pa.Check.str_length(min_value=1)),
        "unit_price": pa.Column(float, nullable=False, checks=pa.Check.greater_than_or_equal_to(0.0)),
        "unit_cost": pa.Column(float, nullable=False, checks=pa.Check.greater_than_or_equal_to(0.0)),
    },
    coerce=True,
)

ORDER_PANDERA_SCHEMA = pa.DataFrameSchema(
    columns={
        "order_line_key": pa.Column(str, nullable=False, unique=True, checks=pa.Check.str_length(min_value=1)),
        "order_id": pa.Column(str, nullable=False, checks=pa.Check.str_length(min_value=1)),
        "customer_id": pa.Column(str, nullable=False, checks=pa.Check.str_length(min_value=1)),
        "product_id": pa.Column(str, nullable=False, checks=pa.Check.str_length(min_value=1)),
        "quantity": pa.Column(int, nullable=False, checks=pa.Check.greater_than(0)),
        "unit_price": pa.Column(float, nullable=False, checks=pa.Check.greater_than_or_equal_to(0.0)),
        "discount_amount": pa.Column(float, nullable=False, checks=pa.Check.greater_than_or_equal_to(0.0)),
        "tax_amount": pa.Column(float, nullable=False, checks=pa.Check.greater_than_or_equal_to(0.0)),
        "total_amount": pa.Column(float, nullable=False, checks=pa.Check.greater_than_or_equal_to(0.0)),
        "order_status": pa.Column(str, nullable=False, checks=pa.Check.isin(sorted(ALLOWED_ORDER_STATUSES))),
    },
    coerce=True,
)

SCHEMA_REGISTRY: dict[str, pa.DataFrameSchema] = {
    "customers": CUSTOMER_PANDERA_SCHEMA,
    "products": PRODUCT_PANDERA_SCHEMA,
    "orders": ORDER_PANDERA_SCHEMA,
}
