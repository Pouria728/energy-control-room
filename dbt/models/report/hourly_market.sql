select
    d.ts_utc,
    d.ts_local,
    d.local_date,
    d.local_hour,
    d.demand_mwh,
    p.spot_price_eur_mwh,
    p.regulated_tariff_eur_mwh,
    w.temperature_c
from {{ ref('demand_hourly') }} as d
left join {{ ref('price_hourly') }} as p on p.ts_utc = d.ts_utc
left join {{ ref('weather_hourly') }} as w on w.ts_utc = d.ts_utc
