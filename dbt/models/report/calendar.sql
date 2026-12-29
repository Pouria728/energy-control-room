with days as (
    select local_date from {{ ref('demand_hourly') }}
    union
    select local_date from {{ ref('hourly_forecast') }}
)
select
    local_date,
    year(local_date) as year_number,
    month(local_date) as month_number,
    datefromparts(year(local_date), month(local_date), 1) as month_start,
    datepart(iso_week, local_date) as iso_week,
    dateadd(day, -(datediff(day, '19000101', local_date) % 7), local_date) as week_start,
    datediff(day, '19000101', local_date) % 7 + 1 as weekday_number, -- Monday = 1
    case when datediff(day, '19000101', local_date) % 7 >= 5 then 1 else 0 end as is_weekend
from days
