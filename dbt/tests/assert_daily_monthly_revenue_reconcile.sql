-- Singular dbt test: verifies daily and monthly revenue aggregations sum identically.
with daily_total as (
    select coalesce(sum(net_revenue), 0) as total_rev from {{ ref('agg_daily_sales') }}
),
monthly_total as (
    select coalesce(sum(net_revenue), 0) as total_rev from {{ ref('agg_monthly_sales') }}
)
select
    d.total_rev as daily_net_revenue,
    m.total_rev as monthly_net_revenue
from daily_total d
cross join monthly_total m
where abs(d.total_rev - m.total_rev) > 0.01
