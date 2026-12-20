-- The vendor list is exported in full every day; keep the latest version of each vendor.
-- History of changes is kept in dim_vendor_history.
with ranked as (
    select *, row_number() over (partition by vendor_id order by batch_date desc, _loaded_at desc) as rn
    from {{ source('raw', 'vendors') }}
)
select
    vendor_id,
    vendor_name,
    category,
    area                              as vendor_area,
    commission_rate::numeric(5, 4)    as commission_rate,
    is_active::boolean                as is_active,
    updated_at::timestamp             as updated_at
from ranked
where rn = 1
