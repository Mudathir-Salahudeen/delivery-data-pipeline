-- Mobile clients sometimes send the same event twice, and some events arrive in a
-- later batch. Deduplicate on event_id, keeping the first copy received.
with ranked as (
    select *, row_number() over (partition by event_id order by batch_date, _loaded_at) as rn
    from {{ source('raw', 'order_events') }}
)
select
    event_id,
    order_id,
    lower(event_type)            as event_type,
    event_at::timestamp          as event_at,
    nullif(rider_id, '')         as rider_id,
    batch_date                   as received_batch_date
from ranked
where rn = 1
