-- Basket value and money actually collected per order.
with items as (
    select order_id, sum(line_total) as subtotal, sum(quantity) as item_count
    from {{ ref('stg_order_items') }}
    group by order_id
),
pay as (
    select
        order_id,
        coalesce(sum(amount) filter (where status = 'successful'), 0) as amount_paid,
        coalesce(-sum(amount) filter (where status = 'refunded'), 0)  as amount_refunded
    from {{ ref('stg_payments') }}
    group by order_id
)
select
    items.order_id,
    items.subtotal,
    items.item_count,
    coalesce(pay.amount_paid, 0)                                   as amount_paid,
    coalesce(pay.amount_refunded, 0)                               as amount_refunded,
    coalesce(pay.amount_paid, 0) - coalesce(pay.amount_refunded, 0) as net_collected
from items
left join pay using (order_id)
