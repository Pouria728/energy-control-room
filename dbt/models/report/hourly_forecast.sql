-- One forecast per hour: the live one when it exists, otherwise the 2026 backtest.
with ranked as (
    select
        cast(switchoffset(ts, 0) as datetime2(0)) as ts_utc,
        cast(ts as date) as local_date,
        datepart(hour, ts) as local_hour,
        run_type,
        baseline_mwh,
        model_mwh,
        row_number() over (partition by ts order by case when run_type = 'live' then 0 else 1 end) as position
    from {{ source('ops', 'demand_forecast') }}
)
select
    f.ts_utc,
    f.local_date,
    f.local_hour,
    f.run_type,
    f.baseline_mwh,
    f.model_mwh,
    d.demand_mwh as actual_mwh,
    100.0 * abs(f.baseline_mwh - d.demand_mwh) / d.demand_mwh as baseline_error_pct,
    100.0 * abs(f.model_mwh - d.demand_mwh) / d.demand_mwh as model_error_pct
from ranked as f
left join {{ ref('demand_hourly') }} as d on d.ts_utc = f.ts_utc
where f.position = 1
