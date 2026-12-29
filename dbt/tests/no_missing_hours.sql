-- Every hour between the first and the last must exist.
with bounds as (
    select min(ts_utc) as first_hour, max(ts_utc) as last_hour from {{ ref('demand_hourly') }}
),
expected as (
    select dateadd(hour, s.value, b.first_hour) as ts_utc
    from bounds as b
    cross apply generate_series(0, datediff(hour, b.first_hour, b.last_hour)) as s
)
select e.ts_utc
from expected as e
left join {{ ref('demand_hourly') }} as d on d.ts_utc = e.ts_utc
where d.ts_utc is null
