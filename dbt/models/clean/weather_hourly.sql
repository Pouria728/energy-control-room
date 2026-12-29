select
    cast(switchoffset(ts, 0) as datetime2(0)) as ts_utc,
    avg(temperature_c) as temperature_c,
    avg(temperature_forecast_c) as temperature_forecast_c
from {{ source('raw', 'weather') }}
group by cast(switchoffset(ts, 0) as datetime2(0))
