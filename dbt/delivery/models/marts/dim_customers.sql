with orders as (
    select customer_id, count(*) as orders, min(order_date) as first_order_date, max(order_date) as last_order_date,
           sum(gross_order_value) filter (where order_status = 'delivered') as lifetime_gov
    from {{ ref('fct_orders') }}
    group by customer_id
)
select
    c.customer_id, c.signup_date, c.home_area,
    coalesce(o.orders, 0) as lifetime_orders,
    o.first_order_date, o.last_order_date,
    coalesce(o.lifetime_gov, 0) as lifetime_gov,
    coalesce(o.orders, 0) > 1 as is_repeat_customer
from {{ ref('stg_customers') }} c
left join orders o using (customer_id)
