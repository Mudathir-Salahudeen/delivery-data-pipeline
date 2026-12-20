-- Type 2 (SCD2) history of vendor attributes, rebuilt from the daily full vendor exports.
-- A new version starts whenever commission rate, active status or category changes.
-- Because it is derived from every raw batch (not captured run by run like a dbt
-- snapshot), backfills and reruns always produce the same, complete history.
with exports as (
    select
        vendor_id, vendor_name, category, area as vendor_area,
        commission_rate::numeric(5, 4) as commission_rate,
        is_active::boolean            as is_active,
        updated_at::timestamp         as updated_at,
        batch_date
    from {{ source('raw', 'vendors') }}
),
compared as (
    select *,
        row_number() over w                as version_seq,
        lag(commission_rate) over w        as prev_commission_rate,
        lag(is_active) over w              as prev_is_active,
        lag(category) over w               as prev_category
    from exports
    window w as (partition by vendor_id order by batch_date)
),
versions as (
    select *
    from compared
    where version_seq = 1
       or commission_rate is distinct from prev_commission_rate
       or is_active is distinct from prev_is_active
       or category is distinct from prev_category
)
select
    {{ dbt.hash(dbt.concat(["vendor_id", "'|'", "cast(batch_date as text)"])) }} as vendor_version_key,
    vendor_id, vendor_name, category, vendor_area, commission_rate, is_active,
    case when version_seq = 1 then timestamp '1900-01-01' else updated_at end as valid_from,
    lead(updated_at) over (partition by vendor_id order by batch_date)         as valid_to,
    lead(updated_at) over (partition by vendor_id order by batch_date) is null as is_current
from versions
