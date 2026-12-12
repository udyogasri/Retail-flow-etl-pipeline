with daily as (
    select * from {{ ref('agg_daily_sales') }}
)
select
    date_trunc('month', order_date)::date as sales_month,
    to_char(order_date, 'YYYY-MM') as year_month,
    sum(total_orders) as total_orders,
    sum(total_line_items) as total_line_items,
    sum(total_units_sold) as total_units_sold,
    sum(gross_revenue)::numeric(14, 2) as gross_revenue,
    sum(total_discount)::numeric(14, 2) as total_discount,
    sum(net_revenue)::numeric(14, 2) as net_revenue,
    sum(total_cost)::numeric(14, 2) as total_cost,
    sum(gross_profit)::numeric(14, 2) as gross_profit,
    round(sum(net_revenue) / nullif(sum(total_orders), 0), 2) as avg_order_value
from daily
group by date_trunc('month', order_date)::date, to_char(order_date, 'YYYY-MM')
order by sales_month
