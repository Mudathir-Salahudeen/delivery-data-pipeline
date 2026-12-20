-- Daily operations scorecard by delivery area: volume, cancellations, speed and on-time rate.
select
    order_date,
    delivery_area,
    count(*)                                                   as orders,
    count(*) filter (where order_status = 'delivered')         as delivered_orders,
    round({{ safe_divide("count(*) filter (where order_status = 'cancelled')", "count(*)") }}, 4) as cancellation_rate,
    round({{ safe_divide("count(*) filter (where is_on_time)", "count(*) filter (where order_status = 'delivered')") }}, 4) as on_time_rate,
    round(avg(delivery_minutes), 1)                            as avg_delivery_minutes,
    percentile_cont(0.5) within group (order by delivery_minutes) as p50_delivery_minutes,
    percentile_cont(0.9) within group (order by delivery_minutes) as p90_delivery_minutes,
    sum(gross_order_value) filter (where order_status = 'delivered') as gross_order_value,
    sum(commission_revenue)                                    as commission_revenue
from {{ ref('fct_orders') }}
group by order_date, delivery_area
