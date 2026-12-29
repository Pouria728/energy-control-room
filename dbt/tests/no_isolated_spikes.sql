-- No hour may stand far above or below the mean of its neighbours, except during the 2025 blackout.
select ts_utc, demand_mwh, neighbour_mean
from (
    select ts_utc, local_date, demand_mwh,
        (lag(demand_mwh) over (order by ts_utc) + lead(demand_mwh) over (order by ts_utc)) / 2 as neighbour_mean
    from {{ ref('demand_hourly') }}
) as h
where (demand_mwh > 1.15 * neighbour_mean or demand_mwh < 0.85 * neighbour_mean)
  and local_date <> '2025-04-28'
