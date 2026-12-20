-- Money collected for a delivered order should equal its gross order value.
-- Severity is warn: a mismatch needs investigating by Finance but should not stop the pipeline.
{{ config(severity='warn') }}
select order_id, gross_order_value, net_collected
from {{ ref('fct_orders') }}
where order_status = 'delivered'
  and abs(gross_order_value - net_collected) > 0.01
