-- Never zero or negative, and never far from the hour 24 hours earlier.
-- 28 April 2025 is excluded with the day after: the Iberian blackout was real.
select ts_utc, demand_mwh, previous_mwh
from (
    select ts_utc, local_date, demand_mwh, lag(demand_mwh, 24) over (order by ts_utc) as previous_mwh
    from {{ ref('demand_hourly') }}
) as h
where demand_mwh <= 0
   or ((demand_mwh > 2 * previous_mwh or demand_mwh < 0.5 * previous_mwh)
       and local_date not in ('2025-04-28', '2025-04-29'))
