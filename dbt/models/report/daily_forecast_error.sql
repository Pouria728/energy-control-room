select
    local_date,
    min(run_type) as run_type,
    avg(baseline_error_pct) as baseline_error_pct,
    avg(model_error_pct) as model_error_pct
from {{ ref('hourly_forecast') }}
where actual_mwh is not null
group by local_date
