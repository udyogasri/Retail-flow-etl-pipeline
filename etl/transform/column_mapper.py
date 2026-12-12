"""Normalize inconsistent source header names into canonical warehouse fields."""

import re
from typing import Any

COMMON_ALIASES: dict[str, dict[str, str]] = {
    "customers": {
        "cust_id": "customer_id",
        "customerid": "customer_id",
        "client_id": "customer_id",
        "id": "customer_id",
        "fname": "first_name",
        "firstname": "first_name",
        "given_name": "first_name",
        "lname": "last_name",
        "lastname": "last_name",
        "surname": "last_name",
        "name": "full_name",
        "fullname": "full_name",
        "customer_name": "full_name",
        "email_address": "email",
        "e_mail": "email",
        "mail": "email",
        "phone_number": "phone",
        "mobile": "phone",
        "tel": "phone",
        "town": "city",
        "province": "state",
        "region": "state",
        "nation": "country",
        "customer_segment": "segment",
        "tier": "segment",
        "updatedat": "updated_at",
        "modified_at": "updated_at",
        "last_updated": "updated_at",
    },
    "products": {
        "prod_id": "product_id",
        "productid": "product_id",
        "sku": "product_id",
        "item_id": "product_id",
        "id": "product_id",
        "name": "product_name",
        "productname": "product_name",
        "title": "product_name",
        "item_name": "product_name",
        "dept": "category",
        "product_category": "category",
        "sub_category": "subcategory",
        "manufacturer": "brand",
        "price": "unit_price",
        "unitprice": "unit_price",
        "list_price": "unit_price",
        "cost": "unit_cost",
        "unitcost": "unit_cost",
        "cost_price": "unit_cost",
        "active": "is_active",
        "enabled": "is_active",
        "updatedat": "updated_at",
        "modified_at": "updated_at",
    },
    "orders": {
        "orderid": "order_id",
        "ord_id": "order_id",
        "order_no": "order_id",
        "order_number": "order_id",
        "order_line_id": "order_line_key",
        "line_id": "order_line_key",
        "cust_id": "customer_id",
        "customerid": "customer_id",
        "client_id": "customer_id",
        "prod_id": "product_id",
        "productid": "product_id",
        "sku": "product_id",
        "item_id": "product_id",
        "orderdate": "order_date",
        "order_dt": "order_date",
        "order_timestamp": "order_date",
        "purchased_at": "order_date",
        "created_at": "order_date",
        "qty": "quantity",
        "units": "quantity",
        "price": "unit_price",
        "unitprice": "unit_price",
        "discount": "discount_amount",
        "disc_amt": "discount_amount",
        "discountamount": "discount_amount",
        "tax": "tax_amount",
        "taxamount": "tax_amount",
        "total": "total_amount",
        "amount": "total_amount",
        "totalamount": "total_amount",
        "order_total": "total_amount",
        "curr": "currency",
        "status": "order_status",
        "orderstatus": "order_status",
        "payment": "payment_method",
        "paymentmethod": "payment_method",
        "channel": "sales_channel",
        "saleschannel": "sales_channel",
        "updatedat": "updated_at",
        "modified_at": "updated_at",
        "last_updated": "updated_at",
    },
}


def canonicalize_header(header: str) -> str:
    """Convert arbitrary header text into lowercase snake_case."""
    cleaned = re.sub(r"[^a-zA-Z0-9]+", "_", header.strip()).strip("_").lower()
    return cleaned


def normalize_row_keys(raw_payload: dict[str, Any], entity_type: str) -> dict[str, Any]:
    """Map inconsistent column aliases to canonical warehouse field names."""
    aliases = COMMON_ALIASES.get(entity_type, {})
    normalized: dict[str, Any] = {}
    for key, value in raw_payload.items():
        snake_key = canonicalize_header(str(key))
        canonical = aliases.get(snake_key, snake_key)
        # Keep first non-empty value if aliases collide
        if canonical not in normalized or normalized[canonical] in (None, ""):
            normalized[canonical] = value
    return normalized
