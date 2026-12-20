{{
  config(
    materialized='incremental',
    unique_key='order_id',
    incremental_strategy='delete+insert',
    on_schema_change='append_new_columns'
  )
}}

-- One row per order with its status, timings, money and the vendor's commission
-- rate *at the time of the order* (from dim_vendor_history).
-- Incremental: each run reprocesses the last `lookback_days` of orders so that
-- late-arriving events (e.g. a delivered event that syncs the next day) are applied.

with orders as (
    select * from {{ ref('stg_orders') }}
    {% if is_incremental() %}
    where order_date >= (select max(order_date) - {{ var('lookback_days') }} from {{ this }})
    {% endif %}
),
timeline as (select * from {{ ref('int_order_timeline') }}),
fin as (select * from {{ ref('int_order_financials') }}),
vendor_history as (select * from {{ ref('dim_vendor_history') }})

select
    o.order_id,
    o.order_date,
    o.created_at,
    o.customer_id,
    o.vendor_id,
    vh.category                                       as vendor_category,
    o.delivery_area,
    t.rider_id,
    o.payment_method,
    case
        when t.cancelled_at is not null then 'cancelled'
        when t.delivered_at is not null then 'delivered'
        else 'in_progress'
    end                                               as order_status,
    o.promised_minutes,
    {{ minutes_between('t.placed_at', 't.accepted_at') }}   as minutes_to_accept,
    {{ minutes_between('t.accepted_at', 't.picked_up_at') }} as prep_minutes,
    {{ minutes_between('t.picked_up_at', 't.delivered_at') }} as ride_minutes,
    {{ minutes_between('t.placed_at', 't.delivered_at') }}   as delivery_minutes,
    case when t.delivered_at is null then null
         else {{ minutes_between('t.placed_at', 't.delivered_at') }} <= o.promised_minutes end as is_on_time,
    f.item_count,
    f.subtotal,
    o.delivery_fee,
    f.subtotal + o.delivery_fee                       as gross_order_value,
    vh.commission_rate,
    case when t.delivered_at is not null
         then round(f.subtotal * vh.commission_rate, 2) else 0 end as commission_revenue,
    f.amount_paid,
    f.amount_refunded,
    f.net_collected,
    t.placed_at,
    t.delivered_at,
    t.cancelled_at,
    current_timestamp                                 as _transformed_at
from orders o
left join timeline t using (order_id)
left join fin f using (order_id)
left join vendor_history vh
    on vh.vendor_id = o.vendor_id
   and o.created_at >= vh.valid_from
   and (o.created_at < vh.valid_to or vh.valid_to is null)
