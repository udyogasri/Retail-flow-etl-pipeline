with raw_source as (
    select
        id as raw_record_id,
        run_id,
        source_name,
        extracted_at,
        trim(coalesce(
            raw_payload->>'product_id',
            raw_payload->>'sku',
            raw_payload->>'SKU',
            raw_payload->>'prod_id'
        )) as product_id,
        regexp_replace(trim(coalesce(
            raw_payload->>'product_name',
            raw_payload->>'title',
            raw_payload->>'Title'
        )), '\s+', ' ', 'g') as product_name,
        coalesce(initcap(nullif(trim(coalesce(raw_payload->>'category', raw_payload->>'Dept')), '')), 'Uncategorized') as category,
        initcap(nullif(trim(raw_payload->>'subcategory'), '')) as subcategory,
        nullif(trim(raw_payload->>'brand'), '') as brand,
        trim(coalesce(raw_payload->>'unit_price', raw_payload->>'Price', '')) as raw_unit_price,
        coalesce(nullif(trim(coalesce(raw_payload->>'unit_cost', raw_payload->>'Cost')), ''), '0') as raw_unit_cost,
        case
            when lower(coalesce(raw_payload->>'is_active', 'true')) in ('true', '1', 'yes', 'y') then true
            else false
        end as is_active,
        nullif(trim(coalesce(raw_payload->>'updated_at', raw_payload->>'UpdatedAt')), '') as raw_updated_at
    from {{ source('raw', 'raw_products') }}
),
valid_products as (
    select
        raw_record_id,
        run_id,
        source_name,
        extracted_at,
        product_id,
        product_name,
        category,
        subcategory,
        brand,
        case
            when raw_unit_price ~ '^[0-9]+(\.[0-9]+)?$' then raw_unit_price::numeric(12, 2)
            else null
        end as unit_price,
        case
            when raw_unit_cost ~ '^[0-9]+(\.[0-9]+)?$' then raw_unit_cost::numeric(12, 2)
            else null
        end as unit_cost,
        is_active,
        case
            when raw_updated_at ~ '^\d{4}-\d{2}-\d{2}' then raw_updated_at::timestamptz
            else extracted_at
        end as source_updated_at
    from raw_source
    where product_id is not null
      and product_id <> ''
      and product_name is not null
      and product_name <> ''
      and raw_unit_price ~ '^[0-9]+(\.[0-9]+)?$'
      and raw_unit_cost ~ '^[0-9]+(\.[0-9]+)?$'
),
deduplicated as (
    select
        *,
        row_number() over (
            partition by product_id
            order by source_updated_at desc, raw_record_id desc
        ) as row_rank
    from valid_products
)
select
    product_id,
    product_name,
    category,
    subcategory,
    brand,
    unit_price,
    unit_cost,
    (unit_price - unit_cost)::numeric(12, 2) as margin_amount,
    is_active,
    source_updated_at,
    source_name,
    run_id as last_run_id,
    extracted_at
from deduplicated
where row_rank = 1
