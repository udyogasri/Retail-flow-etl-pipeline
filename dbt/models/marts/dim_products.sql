with stg as (
    select * from {{ ref('stg_products') }}
)
select
    md5(product_id) as product_sk,
    product_id,
    product_name,
    category,
    subcategory,
    brand,
    unit_price,
    unit_cost,
    margin_amount,
    case
        when unit_price > 0 then round((margin_amount / unit_price) * 100, 2)
        else 0
    end as margin_pct,
    is_active,
    source_updated_at,
    source_name,
    last_run_id
from stg
