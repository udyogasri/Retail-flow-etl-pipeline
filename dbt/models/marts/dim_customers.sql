with stg as (
    select * from {{ ref('stg_customers') }}
)
select
    md5(customer_id) as customer_sk,
    customer_id,
    first_name,
    last_name,
    full_name,
    email,
    phone,
    city,
    state,
    country,
    segment,
    source_updated_at,
    source_name,
    last_run_id
from stg
