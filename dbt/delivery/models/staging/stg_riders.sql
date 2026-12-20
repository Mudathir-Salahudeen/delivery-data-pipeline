with ranked as (
    select *, row_number() over (partition by rider_id order by batch_date desc) as rn
    from {{ source('raw', 'riders') }}
)
select rider_id, area as base_area, vehicle
from ranked
where rn = 1
