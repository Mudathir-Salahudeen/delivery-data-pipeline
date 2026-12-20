with ranked as (
    select *, row_number() over (partition by payment_id order by batch_date desc) as rn
    from {{ source('raw', 'payments') }}
)
select
    payment_id,
    order_id,
    amount::numeric(12, 2)   as amount,
    lower(status)            as status,
    paid_at::timestamp       as paid_at
from ranked
where rn = 1
