"""Deterministic realistic sample dataset generator for RetailFlow."""

import csv
import json
import random
from datetime import UTC, datetime, timedelta
from pathlib import Path


def generate_sample_datasets(output_dir: Path | str = Path("data/sample")) -> dict[str, Path]:
    """Generate realistic e-commerce customers, products, orders CSVs and JSON datasets."""
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    rng = random.Random(42)

    first_names = [
        "Alice",
        "Bob",
        "claire",
        "DAVID",
        "Elena",
        "Frank",
        "grace",
        "Henry",
        "Isabella",
        "jack",
        "Kiran",
        "Liam",
        "Maya",
        "Noah",
        "Olivia",
        "Priya",
        "Quinn",
        "Ryan",
        "Sophia",
        "Tariq",
        "Uma",
        "Victor",
        "Wendy",
        "Xavier",
        "Yara",
        "Zane",
        "Nadia",
        "Omar",
        "Chloe",
        "Ethan",
    ]
    last_names = [
        "Johnson",
        "SMITH",
        "patel",
        "Chen",
        "Garcia",
        "Miller",
        "Wilson",
        "Taylor",
        "Anderson",
        "Thomas",
        "Moore",
        "Martin",
        "Lee",
        "Perez",
        "White",
        "Harris",
        "Clark",
        "Lewis",
        "Walker",
        "Hall",
        "Young",
        "Allen",
        "King",
        "Wright",
        "Scott",
        "Torres",
        "Nguyen",
        "Hill",
        "Flores",
        "Green",
    ]
    cities = [
        ("New York", "NY", "USA"),
        ("Austin", "TX", "USA"),
        ("Seattle", "WA", "USA"),
        ("Chicago", "IL", "USA"),
        ("Toronto", "ON", "Canada"),
        ("London", "LDN", "UK"),
        ("Berlin", "BE", "Germany"),
        ("Bengaluru", "KA", "India"),
    ]
    segments = ["Consumer", "Corporate", "VIP", "Home Office"]

    customers_path = out / "customers.csv"
    customer_ids: list[str] = []
    base_ts = datetime(2026, 1, 5, 9, 0, tzinfo=UTC)

    with customers_path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(
            fh,
            fieldnames=[
                "customer_id",
                "first_name",
                "last_name",
                "email",
                "phone",
                "city",
                "state",
                "country",
                "segment",
                "updated_at",
            ],
        )
        writer.writeheader()
        for idx in range(1, 31):
            cid = f"CUST-{idx:04d}"
            customer_ids.append(cid)
            fname = first_names[idx - 1]
            lname = last_names[idx - 1]
            city, state, country = cities[idx % len(cities)]
            ts = (base_ts + timedelta(days=idx * 2)).isoformat()
            # Introduce realistic whitespace & casing variance for ETL normalization
            raw_fname = f"  {fname} " if idx % 5 == 0 else fname
            writer.writerow(
                {
                    "customer_id": cid,
                    "first_name": raw_fname,
                    "last_name": lname,
                    "email": f"{fname.strip().lower()}.{lname.strip().lower()}@example.com",
                    "phone": f"+1-555-{1000 + idx:04d}",
                    "city": city,
                    "state": state,
                    "country": country,
                    "segment": segments[idx % len(segments)],
                    "updated_at": ts,
                }
            )
        # Duplicate record with newer updated_at (should win during deduplication)
        writer.writerow(
            {
                "customer_id": "CUST-0001",
                "first_name": "Alice",
                "last_name": "Johnson-Updated",
                "email": "ALICE.JOHNSON@EXAMPLE.COM",
                "phone": "+1-555-9901",
                "city": "Boston",
                "state": "MA",
                "country": "USA",
                "segment": "VIP",
                "updated_at": "2026-06-15T10:30:00+00:00",
            }
        )
        # Dirty records to test validation & rejection pipeline
        writer.writerow(
            {
                "customer_id": "CUST-BAD-EMAIL",
                "first_name": "Broken",
                "last_name": "Email",
                "email": "not-an-email",
                "phone": "+1-555-0000",
                "city": "Austin",
                "state": "TX",
                "country": "USA",
                "segment": "Consumer",
                "updated_at": "2026-06-15T10:35:00+00:00",
            }
        )

    catalog = [
        (
            "PROD-1001",
            "Wireless Noise-Canceling Headphones",
            "Electronics",
            "Audio",
            "SoundCore",
            "149.99",
            "72.00",
        ),
        ("PROD-1002", "4K USB-C Docking Station", "Electronics", "Accessories", "Anker", "189.00", "95.00"),
        (
            "PROD-1003",
            "Mechanical Tactile Keyboard",
            "Electronics",
            "Peripherals",
            "Keychron",
            "119.50",
            "55.00",
        ),
        ("PROD-1004", "Ergonomic Vertical Mouse", "Electronics", "Peripherals", "LogiTech", "79.99", "34.00"),
        ("PROD-1005", "Merino Wool Crew Sweater", "Apparel", "Tops", "NordicWear", "89.00", "38.00"),
        ("PROD-1006", "All-Weather Running Jacket", "Apparel", "Outerwear", "StridePro", "129.00", "54.00"),
        ("PROD-1007", "Organic Cotton Chino Pants", "Apparel", "Bottoms", "EverThread", "68.00", "26.00"),
        ("PROD-1008", "Espresso Precision Grinder", "Home & Kitchen", "Coffee", "Breva", "229.00", "115.00"),
        (
            "PROD-1009",
            "Cast Iron Dutch Oven 5Qt",
            "Home & Kitchen",
            "Cookware",
            "HearthCraft",
            "139.00",
            "62.00",
        ),
        (
            "PROD-1010",
            "Smart HEPA Air Purifier",
            "Home & Kitchen",
            "Appliances",
            "PureAir",
            "199.00",
            "98.00",
        ),
        ("PROD-1011", "Carbon Fiber Trail Poles", "Sports", "Hiking", "PeakGear", "95.00", "41.00"),
        (
            "PROD-1012",
            "Insulated Stainless Bottle 32oz",
            "Sports",
            "Hydration",
            "HydroPeak",
            "36.00",
            "12.50",
        ),
        ("PROD-1013", "Non-Slip Natural Yoga Mat", "Sports", "Fitness", "ZenForm", "64.00", "24.00"),
        ("PROD-1014", "Vitamin C Barrier Serum", "Beauty", "Skincare", "LumaLab", "48.00", "14.00"),
        ("PROD-1015", "Botanical Repair Hair Mask", "Beauty", "Haircare", "Botanica", "34.00", "11.00"),
        ("PROD-1016", "27-Inch IPS QHD Monitor", "Electronics", "Displays", "ViewCraft", "329.00", "185.00"),
        (
            "PROD-1017",
            "Smart Fitness GPS Watch",
            "Electronics",
            "Wearables",
            "PulseTrack",
            "249.00",
            "130.00",
        ),
        ("PROD-1018", "Ceramic Pour-Over Kettle", "Home & Kitchen", "Coffee", "FellowBrew", "74.00", "31.00"),
        ("PROD-1019", "Trail Running Cushioned Shoes", "Sports", "Footwear", "AeroStride", "142.00", "64.00"),
        ("PROD-1020", "Mineral Daily Sunscreen SPF50", "Beauty", "Skincare", "SolShield", "29.00", "9.50"),
    ]

    products_path = out / "products.csv"
    with products_path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(
            fh,
            fieldnames=[
                "product_id",
                "product_name",
                "category",
                "subcategory",
                "brand",
                "unit_price",
                "unit_cost",
                "is_active",
                "updated_at",
            ],
        )
        writer.writeheader()
        for idx, (pid, pname, cat, subcat, brand, price, cost) in enumerate(catalog):
            writer.writerow(
                {
                    "product_id": pid,
                    "product_name": pname,
                    "category": cat,
                    "subcategory": subcat,
                    "brand": brand,
                    "unit_price": price,
                    "unit_cost": cost,
                    "is_active": "true",
                    "updated_at": (base_ts + timedelta(days=idx)).isoformat(),
                }
            )
        # Invalid product row (negative unit_price) to verify quarantine
        writer.writerow(
            {
                "product_id": "PROD-BAD-999",
                "product_name": "Invalid Price Item",
                "category": "Electronics",
                "subcategory": "Audio",
                "brand": "BadBrand",
                "unit_price": "-15.00",
                "unit_cost": "10.00",
                "is_active": "true",
                "updated_at": "2026-06-15T00:00:00+00:00",
            }
        )

    orders_path = out / "orders.csv"
    statuses = ["completed", "completed", "completed", "shipped", "processing", "cancelled"]
    channels = ["web", "mobile_app", "marketplace"]
    payments = ["credit_card", "debit_card", "paypal", "apple_pay"]

    order_rows: list[dict[str, str]] = []
    start_order_dt = datetime(2026, 1, 10, 8, 15, tzinfo=UTC)
    for idx in range(1, 91):
        oid = f"ORD-{10000 + idx}"
        cid = customer_ids[(idx * 3) % len(customer_ids)]
        prod = catalog[(idx * 7) % len(catalog)]
        pid = prod[0]
        unit_price = float(prod[5])
        qty = rng.randint(1, 4)
        discount = round(unit_price * qty * (0.10 if idx % 4 == 0 else 0.0), 2)
        tax = round((unit_price * qty - discount) * 0.08, 2)
        total = round(unit_price * qty - discount + tax, 2)
        order_dt = start_order_dt + timedelta(days=idx * 2, hours=idx % 12)
        # Mix valid date string formats to exercise standardization
        if idx % 3 == 0:
            order_date_str = order_dt.strftime("%m/%d/%Y %H:%M:%S")
        elif idx % 5 == 0:
            order_date_str = order_dt.strftime("%Y-%m-%d")
        else:
            order_date_str = order_dt.isoformat()

        order_rows.append(
            {
                "order_id": oid,
                "customer_id": cid,
                "product_id": pid,
                "order_date": order_date_str,
                "quantity": str(qty),
                "unit_price": f"{unit_price:.2f}",
                "discount_amount": f"{discount:.2f}" if idx % 7 != 0 else "",
                "tax_amount": f"{tax:.2f}",
                "total_amount": f"{total:.2f}",
                "currency": "USD",
                "order_status": statuses[idx % len(statuses)],
                "payment_method": payments[idx % len(payments)],
                "sales_channel": channels[idx % len(channels)],
                "updated_at": (order_dt + timedelta(hours=1)).isoformat(),
            }
        )

    # Duplicate line item with updated status
    dup_row = dict(order_rows[0])
    dup_row["order_status"] = "completed"
    dup_row["updated_at"] = "2026-07-01T12:00:00+00:00"
    order_rows.append(dup_row)

    # Intentional dirty order records for rejection tests:
    # 1) Negative total amount
    order_rows.append(
        {
            "order_id": "ORD-BAD-AMOUNT",
            "customer_id": "CUST-0002",
            "product_id": "PROD-1001",
            "order_date": "2026-06-20T14:00:00+00:00",
            "quantity": "1",
            "unit_price": "149.99",
            "discount_amount": "0.00",
            "tax_amount": "0.00",
            "total_amount": "-45.00",
            "currency": "USD",
            "order_status": "completed",
            "payment_method": "credit_card",
            "sales_channel": "web",
            "updated_at": "2026-06-20T14:05:00+00:00",
        }
    )
    # 2) Unknown product reference
    order_rows.append(
        {
            "order_id": "ORD-BAD-PROD",
            "customer_id": "CUST-0003",
            "product_id": "PROD-MISSING-777",
            "order_date": "2026-06-21T14:00:00+00:00",
            "quantity": "2",
            "unit_price": "50.00",
            "discount_amount": "0.00",
            "tax_amount": "8.00",
            "total_amount": "108.00",
            "currency": "USD",
            "order_status": "completed",
            "payment_method": "paypal",
            "sales_channel": "web",
            "updated_at": "2026-06-21T14:05:00+00:00",
        }
    )

    with orders_path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(order_rows[0].keys()))
        writer.writeheader()
        writer.writerows(order_rows)

    # Extra JSON orders dataset demonstrating JSON extraction & inconsistent headers
    json_orders_path = out / "orders_extra.json"
    json_records = []
    for idx in range(1, 13):
        prod = catalog[idx % len(catalog)]
        unit_price = float(prod[5])
        qty = (idx % 3) + 1
        tax = round(unit_price * qty * 0.08, 2)
        total = round(unit_price * qty + tax, 2)
        order_dt = datetime(2026, 7, 1 + idx, 15, 30, tzinfo=UTC)
        json_records.append(
            {
                "OrderID": f"ORD-JSON-{2000 + idx}",
                "Cust_ID": customer_ids[idx % len(customer_ids)],
                "SKU": prod[0],
                "OrderDate": order_dt.isoformat(),
                "Qty": qty,
                "UnitPrice": unit_price,
                "Discount": 0.0,
                "Tax": tax,
                "TotalAmount": total,
                "Status": "completed",
                "PaymentMethod": "credit_card",
                "Channel": "mobile_app",
                "UpdatedAt": order_dt.isoformat(),
            }
        )
    json_orders_path.write_text(json.dumps({"records": json_records}, indent=2), encoding="utf-8")

    return {
        "customers_csv": customers_path,
        "products_csv": products_path,
        "orders_csv": orders_path,
        "orders_json": json_orders_path,
    }


if __name__ == "__main__":
    generated = generate_sample_datasets()
    for name, path in generated.items():
        print(f"Generated {name}: {path}")
