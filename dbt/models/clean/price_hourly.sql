-- The spot market moved from hourly to 15-minute prices in October 2025. Averaging by UTC hour
-- puts both periods on the same footing.
with quarter as (
    select
        cast(dateadd(minute, -datepart(minute, ts), switchoffset(ts, 0)) as datetime2(0)) as ts_utc,
        series_id,
        value_eur_mwh
    from {{ source('raw', 'price') }}
)
select
    ts_utc,
    avg(case when series_id = '600' then value_eur_mwh end) as spot_price_eur_mwh,
    avg(case when series_id = '1001' then value_eur_mwh end) as regulated_tariff_eur_mwh
from quarter
group by ts_utc
