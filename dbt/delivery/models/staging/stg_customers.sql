with ranked as (
    select *, row_number() over (partition by customer_id order by batch_date) as rn
    from {{ source('raw', 'customers') }}
)
select customer_id, signup_date::date as signup_date, area as home_area
from ranked
where rn = 1
