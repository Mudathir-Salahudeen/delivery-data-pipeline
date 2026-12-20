-- Turn the event stream into one row per order with a timestamp for each stage.
select
    order_id,
    min(event_at) filter (where event_type = 'placed')     as placed_at,
    min(event_at) filter (where event_type = 'accepted')   as accepted_at,
    min(event_at) filter (where event_type = 'picked_up')  as picked_up_at,
    max(event_at) filter (where event_type = 'delivered')  as delivered_at,
    min(event_at) filter (where event_type = 'cancelled')  as cancelled_at,
    max(rider_id) filter (where event_type in ('picked_up', 'delivered')) as rider_id,
    max(received_batch_date)                               as last_event_batch_date
from {{ ref('stg_order_events') }}
group by order_id
