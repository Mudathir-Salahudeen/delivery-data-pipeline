{% macro minutes_between(start_ts, end_ts) -%}
    round((extract(epoch from ({{ end_ts }} - {{ start_ts }})) / 60.0)::numeric, 1)
{%- endmacro %}

{% macro safe_divide(numerator, denominator) -%}
    case when {{ denominator }} = 0 or {{ denominator }} is null then null
         else ({{ numerator }})::numeric / {{ denominator }} end
{%- endmacro %}
