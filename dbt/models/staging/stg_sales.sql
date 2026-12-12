with raw_source as (
    select
        id as raw_record_id,
        run_id,
        source_name,
        source_type,
        extracted_at,
        trim(coalesce(
            raw_payload->>'order_id',
            raw_payload->>'OrderID',
            raw_payload->>'ord_id'
        )) as order_id,
        trim(coalesce(
            raw_payload->>'customer_id',
            raw_payload->>'Cust_ID',
            raw_payload->>'cust_id'
        )) as customer_id,
        trim(coalesce(
            raw_payload->>'product_id',
            raw_payload->>'SKU',
            raw_payload->>'sku',
            raw_payload->>'prod_id'
        )) as product_id,
        nullif(trim(coalesce(raw_payload->>'order_line_key', raw_payload->>'order_line_id')), '') as explicit_line_key,
        trim(coalesce(
            raw_payload->>'order_date',
            raw_payload->>'OrderDate',
            raw_payload->>'order_dt'
        )) as raw_order_date,
        trim(coalesce(raw_payload->>'quantity', raw_payload->>'Qty', raw_payload->>'qty', '')) as raw_quantity,
        trim(coalesce(raw_payload->>'unit_price', raw_payload->>'UnitPrice', raw_payload->>'price', '')) as raw_unit_price,
        coalesce(nullif(trim(coalesce(raw_payload->>'discount_amount', raw_payload->>'Discount')), ''), '0') as raw_discount,
        coalesce(nullif(trim(coalesce(raw_payload->>'tax_amount', raw_payload->>'Tax')), ''), '0') as raw_tax,
        trim(coalesce(raw_payload->>'total_amount', raw_payload->>'TotalAmount', raw_payload->>'total', '')) as raw_total,
        upper(coalesce(nullif(trim(raw_payload->>'currency'), ''), 'USD')) as currency,
        lower(coalesce(nullif(trim(coalesce(raw_payload->>'order_status', raw_payload->>'Status')), ''), 'completed')) as order_status,
        lower(nullif(trim(coalesce(raw_payload->>'payment_method', raw_payload->>'PaymentMethod')), '')) as payment_method,
        lower(coalesce(nullif(trim(coalesce(raw_payload->>'sales_channel', raw_payload->>'Channel')), ''), 'web')) as sales_channel,
        nullif(trim(coalesce(raw_payload->>'updated_at', raw_payload->>'UpdatedAt')), '') as raw_updated_at
    from {{ source('raw', 'raw_orders') }}
),
validated as (
    select
        raw_record_id,
        run_id,
        source_name,
        source_type,
        extracted_at,
        coalesce(explicit_line_key, order_id || ':' || product_id) as order_line_key,
        order_id,
        customer_id,
        product_id,
        case
            when raw_order_date ~ '^\d{2}/\d{2}/\d{4}' then to_timestamp(raw_order_date, 'MM/DD/YYYY HH24:MI:SS')::timestamptz
            when raw_order_date ~ '^\d{4}-\d{2}-\d{2}' then raw_order_date::timestamptz
            else null
        end as order_timestamp,
        case when raw_quantity ~ '^[1-9][0-9]*$' then raw_quantity::integer else null end as quantity,
        case when raw_unit_price ~ '^[0-9]+(\.[0-9]+)?$' then raw_unit_price::numeric(12, 2) else null end as unit_price,
        case when raw_discount ~ '^[0-9]+(\.[0-9]+)?$' then raw_discount::numeric(12, 2) else null end as discount_amount,
        case when raw_tax ~ '^[0-9]+(\.[0-9]+)?$' then raw_tax::numeric(12, 2) else null end as tax_amount,
        case when raw_total ~ '^[0-9]+(\.[0-9]+)?$' then raw_total::numeric(12, 2) else null end as total_amount,
        currency,
        order_status,
        payment_method,
        sales_channel,
        case
            when raw_updated_at ~ '^\d{4}-\d{2}-\d{2}' then raw_updated_at::timestamptz
            else extracted_at
        end as source_updated_at
    from raw_source
    where order_id is not null and order_id <> ''
      and customer_id is not null and customer_id <> ''
      and product_id is not null and product_id <> ''
      and (raw_order_date ~ '^\d{2}/\d{2}/\d{4}' or raw_order_date ~ '^\d{4}-\d{2}-\d{2}')
      and raw_quantity ~ '^[1-9][0-9]*$'
      and raw_unit_price ~ '^[0-9]+(\.[0-9]+)?$'
      and raw_discount ~ '^[0-9]+(\.[0-9]+)?$'
      and raw_tax ~ '^[0-9]+(\.[0-9]+)?$'
      and raw_total ~ '^[0-9]+(\.[0-9]+)?$'
      and order_status in ('pending', 'processing', 'shipped', 'completed', 'cancelled', 'refunded')
),
deduplicated as (
    select
        *,
        row_number() over (
            partition by order_line_key
            order by source_updated_at desc, raw_record_id desc
        ) as row_rank
    from validated
)
select
    order_line_key,
    order_id,
    customer_id,
    product_id,
    order_timestamp,
    order_timestamp::date as order_date,
    quantity,
    unit_price,
    discount_amount,
    tax_amount,
    total_amount,
    currency,
    order_status,
    payment_method,
    sales_channel,
    source_updated_at,
    source_name,
    source_type,
    run_id as last_run_id
from deduplicated
where row_rank = 1
