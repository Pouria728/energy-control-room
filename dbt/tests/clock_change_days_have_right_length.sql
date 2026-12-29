-- A day has 24 hours, except 23 in March and 25 in October when the clocks change.
select local_date, count(*) as hours_found
from {{ ref('demand_hourly') }}
group by local_date
having count(*) <> datediff(
    hour,
    cast(local_date as datetime2(0)) at time zone 'Romance Standard Time',
    cast(dateadd(day, 1, local_date) as datetime2(0)) at time zone 'Romance Standard Time')
