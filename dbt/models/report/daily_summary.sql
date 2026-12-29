with market as (
    select
        local_date,
        sum(demand_mwh) as demand_mwh,
        max(demand_mwh) as peak_demand_mw,
        avg(spot_price_eur_mwh) as avg_spot_price_eur_mwh,
        min(spot_price_eur_mwh) as min_spot_price_eur_mwh,
        max(spot_price_eur_mwh) as max_spot_price_eur_mwh,
        avg(temperature_c) as avg_temperature_c
    from {{ ref('hourly_market') }}
    group by local_date
),
peak as (
    select local_date, local_hour,
           row_number() over (partition by local_date order by demand_mwh desc, ts_utc) as position
    from {{ ref('hourly_market') }}
),
mix as (
    select
        local_date,
        sum(generation_mwh) as generation_mwh,
        sum(case when is_renewable = 1 then share_pct else 0 end) as renewable_share_pct,
        sum(case when source_group = 'Wind' then share_pct else 0 end) as wind_share_pct,
        sum(case when source_group = 'Solar' then share_pct else 0 end) as solar_share_pct,
        sum(case when source_group = 'Gas' then share_pct else 0 end) as gas_share_pct,
        sum(case when source_group = 'Nuclear' then share_pct else 0 end) as nuclear_share_pct
    from {{ ref('daily_generation') }}
    group by local_date
)
select
    m.local_date,
    m.demand_mwh,
    m.peak_demand_mw,
    p.local_hour as peak_hour,
    m.avg_spot_price_eur_mwh,
    m.min_spot_price_eur_mwh,
    m.max_spot_price_eur_mwh,
    m.avg_temperature_c,
    x.generation_mwh,
    x.renewable_share_pct,
    x.wind_share_pct,
    x.solar_share_pct,
    x.gas_share_pct,
    x.nuclear_share_pct
from market as m
join peak as p on p.local_date = m.local_date and p.position = 1
left join mix as x on x.local_date = m.local_date
