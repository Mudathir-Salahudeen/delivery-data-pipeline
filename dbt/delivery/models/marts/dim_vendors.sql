-- Current vendor attributes plus lifetime performance.
with perf as (
    select
        vendor_id,
        count(*)                                             as lifetime_orders,
        count(*) filter (where order_status = 'delivered')   as delivered_orders,
        sum(gross_order_value) filter (where order_status = 'delivered') as lifetime_gov,
        min(order_date)                                      as first_order_date,
        max(order_date)                                      as last_order_date
    from {{ ref('fct_orders') }}
    group by vendor_id
)
select
    v.vendor_id, v.vendor_name, v.category, v.vendor_area, v.commission_rate, v.is_active,
    coalesce(p.lifetime_orders, 0) as lifetime_orders,
    coalesce(p.delivered_orders, 0) as delivered_orders,
    coalesce(p.lifetime_gov, 0) as lifetime_gov,
    p.first_order_date, p.last_order_date
from {{ ref('stg_vendors') }} v
left join perf p using (vendor_id)
