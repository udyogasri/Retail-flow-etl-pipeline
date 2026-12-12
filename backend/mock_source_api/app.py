"""Simulated external e-commerce REST API for incremental sales extraction."""

from datetime import UTC, datetime, timedelta
from typing import Any

from fastapi import FastAPI, HTTPException, Query

app = FastAPI(
    title="External E-Commerce Sales Feed Simulator",
    version="0.1.0",
    description="Simulates a paginated external REST API returning incremental sales order events.",
)


def _generate_feed_orders() -> list[dict[str, Any]]:
    """Build deterministic realistic external API sales orders."""
    catalog = [
        ("PROD-1001", 149.99),
        ("PROD-1002", 189.00),
        ("PROD-1003", 119.50),
        ("PROD-1005", 89.00),
        ("PROD-1008", 229.00),
        ("PROD-1010", 199.00),
        ("PROD-1016", 329.00),
        ("PROD-1017", 249.00),
    ]
    orders: list[dict[str, Any]] = []
    base = datetime(2026, 7, 15, 10, 0, tzinfo=UTC)
    for idx in range(1, 25):
        pid, price = catalog[idx % len(catalog)]
        cid = f"CUST-{(idx % 25) + 1:04d}"
        qty = (idx % 3) + 1
        discount = round(price * qty * (0.05 if idx % 3 == 0 else 0.0), 2)
        tax = round((price * qty - discount) * 0.08, 2)
        total = round(price * qty - discount + tax, 2)
        ts = base + timedelta(hours=idx * 6)
        orders.append(
            {
                "order_id": f"ORD-API-{5000 + idx}",
                "customer_id": cid,
                "product_id": pid,
                "order_date": ts.isoformat(),
                "quantity": qty,
                "unit_price": price,
                "discount_amount": discount,
                "tax_amount": tax,
                "total_amount": total,
                "currency": "USD",
                "order_status": "completed" if idx % 6 != 0 else "shipped",
                "payment_method": "credit_card",
                "sales_channel": "api_partner",
                "updated_at": ts.isoformat(),
            }
        )
    return orders


_FEED_ORDERS = _generate_feed_orders()


@app.get("/health")
def health() -> dict[str, str]:
    """Readiness probe for Docker healthchecks."""
    return {"status": "healthy"}


@app.get("/v1/orders")
def list_external_orders(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=10, ge=1, le=100),
    updated_since: str | None = Query(default=None),
    simulate_error: bool = Query(default=False),
) -> dict[str, Any]:
    """Return paginated sales orders optionally filtered by updated_since ISO timestamp."""
    if simulate_error:
        raise HTTPException(status_code=503, detail="Simulated upstream sales API outage")

    filtered = _FEED_ORDERS
    if updated_since:
        since_dt = datetime.fromisoformat(updated_since.replace("Z", "+00:00"))
        if since_dt.tzinfo is None:
            since_dt = since_dt.replace(tzinfo=UTC)
        filtered = [row for row in _FEED_ORDERS if datetime.fromisoformat(row["updated_at"]) > since_dt]

    total = len(filtered)
    start = (page - 1) * page_size
    end = start + page_size
    items = filtered[start:end]
    return {
        "items": items,
        "page": page,
        "page_size": page_size,
        "total": total,
        "has_next": end < total,
    }
