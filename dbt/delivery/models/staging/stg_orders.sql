-- One row per order. If an order appears in more than one batch, keep the latest copy.
with ranked as (
    select *, row_number() over (partition by order_id order by batch_date desc, _loaded_at desc) as rn
    from {{ source('raw', 'orders') }}
)
select
    order_id,
    customer_id,
    vendor_id,
    delivery_area,
    created_at::timestamp            as created_at,
    created_at::date                 as order_date,
    promised_minutes::int            as promised_minutes,
    delivery_fee::numeric(12, 2)     as delivery_fee,
    lower(payment_method)            as payment_method,
    batch_date
from ranked
where rn = 1
