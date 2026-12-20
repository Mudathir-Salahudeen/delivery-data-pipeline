select
    f.order_date,
    f.rider_id,
    r.base_area,
    r.vehicle,
    count(*)                                   as deliveries,
    round(avg(f.ride_minutes), 1)              as avg_ride_minutes,
    round({{ safe_divide("count(*) filter (where f.is_on_time)", "count(*)") }}, 4) as on_time_rate
from {{ ref('fct_orders') }} f
left join {{ ref('stg_riders') }} r using (rider_id)
where f.order_status = 'delivered' and f.rider_id is not null
group by f.order_date, f.rider_id, r.base_area, r.vehicle
