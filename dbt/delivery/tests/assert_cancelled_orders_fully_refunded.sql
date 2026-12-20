-- If a paid order is cancelled, the customer must get the money back.
select order_id, amount_paid, amount_refunded
from {{ ref('fct_orders') }}
where order_status = 'cancelled'
  and amount_paid > 0
  and amount_refunded < amount_paid
