select
    order_date,
    vendor_id,
    vendor_category,
    count(*)                                                    as orders,
    round({{ safe_divide("count(*) filter (where order_status = 'cancelled')", "count(*)") }}, 4) as cancellation_rate,
    round(avg(prep_minutes), 1)                                 as avg_prep_minutes,
    sum(gross_order_value) filter (where order_status = 'delivered') as gross_order_value,
    sum(commission_revenue)                                     as commission_revenue
from {{ ref('fct_orders') }}
group by order_date, vendor_id, vendor_category
