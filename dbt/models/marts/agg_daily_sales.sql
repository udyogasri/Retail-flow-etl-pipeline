with facts as (
    select * from {{ ref('fct_sales') }}
    where order_status <> 'cancelled'
)
select
    order_date,
    date_key,
    count(distinct order_id) as total_orders,
    count(*) as total_line_items,
    sum(quantity) as total_units_sold,
    sum(gross_amount)::numeric(14, 2) as gross_revenue,
    sum(discount_amount)::numeric(14, 2) as total_discount,
    sum(net_revenue)::numeric(14, 2) as net_revenue,
    sum(cost_amount)::numeric(14, 2) as total_cost,
    sum(profit_amount)::numeric(14, 2) as gross_profit,
    round(sum(net_revenue) / nullif(count(distinct order_id), 0), 2) as avg_order_value
from facts
group by order_date, date_key
order by order_date
