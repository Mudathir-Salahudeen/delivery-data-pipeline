-- A delivered order must be placed before it is picked up, and picked up before it is delivered.
select order_id, placed_at, delivered_at
from {{ ref('fct_orders') }}
where order_status = 'delivered'
  and (delivered_at < placed_at or ride_minutes < 0 or prep_minutes < 0)
