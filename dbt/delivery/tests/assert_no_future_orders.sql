select order_id, created_at
from {{ ref('fct_orders') }}
where created_at > current_timestamp + interval '1 hour'
