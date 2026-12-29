-- From 1 Nov 2024 to 30 Nov 2026 the 00:00 UTC hour looks overstated, often by more than half. In the other
-- months it is 0.98 to 1.01 times the mean of its two neighbours, so when it exceeds 1.03 it is replaced by
-- 0.99 times that mean. The evidence, and what it does not show, is in docs/data_quality.md.
with hours as (
    select
        cast(switchoffset(ts, 0) as datetime2(0)) as ts_utc,
        cast(ts as datetime2(0)) as ts_local,
        cast(ts as date) as local_date,
        datepart(hour, ts) as local_hour,
        value_mwh as reported_mwh,
        (lag(value_mwh) over (order by ts) + lead(value_mwh) over (order by ts)) / 2 as neighbour_mean
    from {{ source('raw', 'demand') }}
),
checked as (
    select *,
        case when datepart(hour, ts_utc) = 0 and reported_mwh > 1.03 * neighbour_mean then 1 else 0 end as is_corrected
    from hours
)
select
    ts_utc,
    ts_local,
    local_date,
    local_hour,
    case when is_corrected = 1 then 0.99 * neighbour_mean else reported_mwh end as demand_mwh,
    reported_mwh,
    is_corrected
from checked
