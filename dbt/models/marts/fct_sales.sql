with sales as (
    select * from {{ ref('stg_sales') }}
),
customers as (
    select customer_sk, customer_id from {{ ref('dim_customers') }}
),
products as (
    select product_sk, product_id, unit_cost from {{ ref('dim_products') }}
)
select
    md5(s.order_line_key) as sales_sk,
    s.order_line_key,
    s.order_id,
    c.customer_sk,
    c.customer_id,
    p.product_sk,
    p.product_id,
    to_char(s.order_date, 'YYYYMMDD')::integer as date_key,
    s.order_date,
    s.order_timestamp,
    s.quantity,
    s.unit_price,
    s.discount_amount,
    s.tax_amount,
    (s.quantity * s.unit_price)::numeric(12, 2) as gross_amount,
    greatest(0, (s.quantity * s.unit_price) - s.discount_amount)::numeric(12, 2) as net_revenue,
    (s.quantity * p.unit_cost)::numeric(12, 2) as cost_amount,
    (greatest(0, (s.quantity * s.unit_price) - s.discount_amount) - (s.quantity * p.unit_cost))::numeric(12, 2) as profit_amount,
    s.currency,
    s.order_status,
    s.payment_method,
    s.sales_channel,
    s.source_name,
    s.source_type,
    s.last_run_id
from sales s
inner join customers c on s.customer_id = c.customer_id
inner join products p on s.product_id = p.product_id
