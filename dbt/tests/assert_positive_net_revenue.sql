-- Singular dbt test: fails if any fact_sales record contains negative net revenue.
select
    order_line_key,
    net_revenue
from {{ ref('fct_sales') }}
where net_revenue < 0
