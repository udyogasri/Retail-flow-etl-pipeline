with raw_source as (
    select
        id as raw_record_id,
        run_id,
        source_name,
        extracted_at,
        trim(coalesce(
            raw_payload->>'customer_id',
            raw_payload->>'cust_id',
            raw_payload->>'Cust_ID',
            raw_payload->>'customerid'
        )) as customer_id,
        initcap(regexp_replace(trim(coalesce(raw_payload->>'first_name', raw_payload->>'FirstName', '')), '\s+', ' ', 'g')) as first_name,
        initcap(regexp_replace(trim(coalesce(raw_payload->>'last_name', raw_payload->>'LastName', '')), '\s+', ' ', 'g')) as last_name,
        initcap(regexp_replace(trim(coalesce(
            raw_payload->>'full_name',
            concat_ws(' ', raw_payload->>'first_name', raw_payload->>'last_name'),
            concat_ws(' ', raw_payload->>'FirstName', raw_payload->>'LastName')
        )), '\s+', ' ', 'g')) as full_name,
        lower(trim(coalesce(
            raw_payload->>'email',
            raw_payload->>'E-mail',
            raw_payload->>'email_address'
        ))) as email,
        nullif(trim(raw_payload->>'phone'), '') as phone,
        initcap(nullif(trim(raw_payload->>'city'), '')) as city,
        nullif(trim(raw_payload->>'state'), '') as state,
        coalesce(nullif(trim(raw_payload->>'country'), ''), 'Unknown') as country,
        coalesce(initcap(nullif(trim(raw_payload->>'segment'), '')), 'Consumer') as segment,
        nullif(trim(coalesce(raw_payload->>'updated_at', raw_payload->>'UpdatedAt')), '') as raw_updated_at
    from {{ source('raw', 'raw_customers') }}
),
valid_customers as (
    select
        raw_record_id,
        run_id,
        source_name,
        extracted_at,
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
        case
            when raw_updated_at ~ '^\d{4}-\d{2}-\d{2}' then raw_updated_at::timestamptz
            else extracted_at
        end as source_updated_at
    from raw_source
    where customer_id is not null
      and customer_id <> ''
      and full_name is not null
      and full_name <> ''
      and email ~ '^[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}$'
),
deduplicated as (
    select
        *,
        row_number() over (
            partition by customer_id
            order by source_updated_at desc, raw_record_id desc
        ) as row_rank
    from valid_customers
)
select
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
    run_id as last_run_id,
    extracted_at
from deduplicated
where row_rank = 1
