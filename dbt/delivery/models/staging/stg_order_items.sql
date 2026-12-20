with ranked as (
    select *, row_number() over (partition by order_item_id order by batch_date desc) as rn
    from {{ source('raw', 'order_items') }}
)
select
    order_item_id,
    order_id,
    item_name,
    quantity::int                              as quantity,
    unit_price::numeric(12, 2)                 as unit_price,
    quantity::int * unit_price::numeric(12, 2) as line_total
from ranked
where rn = 1
